"""Fixed internal worker. Only its parent-owned pipes admit the frozen cases."""

from __future__ import annotations

import ctypes
import hashlib
import importlib.util
import json
import os
import signal
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import cast

_BOOT_PACKET: dict[str, object] | None = None


def _bootstrap() -> dict[str, object]:
    if (
        len(sys.argv) != 1
        or not sys.flags.isolated
        or Path(__file__).absolute() != Path("/proof/worker.py")
    ):
        raise RuntimeError("internal_entry_required")
    for descriptor in (3, 4, 5):
        info = os.fstat(descriptor)
        if not stat.S_ISFIFO(info.st_mode) or info.st_uid != os.getuid():
            raise RuntimeError("private_pipe_required")
    raw = bytearray()
    while not raw.endswith(b"\n"):
        part = os.read(3, 1)
        if not part or len(raw) >= 65536:
            raise RuntimeError("internal_packet_size")
        raw.extend(part)
    packet = cast(dict[str, object], json.loads(raw))
    if set(packet) != {
        "case_id",
        "run_id",
        "mode",
        "source_hashes",
        "peer_port",
        "fault",
        "command_id",
    }:
        raise RuntimeError("internal_packet_keys")
    hashes = packet["source_hashes"]
    if not isinstance(hashes, dict):
        raise TypeError("internal_hashes")
    for name in ("contract", "isolation", "artifact_scan", "synthetic_api"):
        path = Path("/proof") / (name + ".py")
        info = path.lstat()
        data = path.read_bytes()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o022
            or hashlib.sha256(data).hexdigest() != hashes.get(name + ".py")
        ):
            raise RuntimeError("internal_source_identity")
        specification = importlib.util.spec_from_file_location(name, path)
        if specification is None or specification.loader is None:
            raise RuntimeError("fixed_source_loader")
        module = importlib.util.module_from_spec(specification)
        sys.modules[name] = module
        specification.loader.exec_module(module)
    return packet


if __name__ == "__main__":
    try:
        _BOOT_PACKET = _bootstrap()
    except (OSError, ValueError, RuntimeError):
        sys.exit(2)

from artifact_scan import Scanner, detector_controls
from contract import (
    BASELINE,
    CASE_IDS,
    COMMAND_IDS,
    COMMANDS,
    JSON,
    PROFILE,
    PROVIDER,
    Failure,
    Invalid,
    Record,
    choice,
    counters,
    encode,
    integer,
    mapping,
    require,
    sequence,
    strict_json,
    string,
)
from isolation import (
    Capture,
    Journal,
    PluginTracer,
    fixed_ipc_probe,
    native_identity,
    start_fixed_engine,
    write_private,
)
from synthetic_api import SyntheticAPI

STOP = False


def _stop(_signum: int, _frame: object) -> None:
    global STOP
    STOP = True


def packet() -> Record:
    data = bytearray()
    while not data.endswith(b"\n"):
        value = os.read(3, 1)
        require(bool(value) and len(data) < 65536, "control_packet")
        data.extend(value)
    return mapping(strict_json(bytes(data)))


def await_release(command: str) -> None:
    require(packet() == {"release": command}, "command_barrier")


def generated_canaries() -> dict[str, str]:
    return {
        name: "gmi_" + name + "_" + os.urandom(24).hex()
        for name in ("token", "initial_secret", "login_v1", "old", "new")
    }


def inspect_engine_document(command: str, data: bytes) -> None:
    value = mapping(strict_json(data))
    if command == "version":
        require(
            value.get("terraform_version") == "1.15.9"
            and value.get("platform") == "linux_amd64",
            "native_engine_version",
        )
    elif command == "schema":
        providers = mapping(value.get("provider_schemas"))
        provider = mapping(providers.get(PROVIDER))
        resources = mapping(provider.get("resource_schemas"))
        attributes = mapping(
            mapping(
                mapping(resources.get("auth0_client_credentials")).get("block")
            ).get("attributes")
        )
        secret = mapping(attributes.get("client_secret_wo"))
        require(
            secret.get("write_only") is True and secret.get("sensitive") is True,
            "native_write_only_schema",
        )
        require(
            mapping(attributes.get("client_secret_wo_version")).get("type") == "number",
            "native_version_schema",
        )
    elif command == "show_plan":
        changes = sequence(value.get("resource_changes"))
        require(len(changes) == 2, "plan_resource_count")
        require(
            {string(mapping(change).get("address")) for change in changes}
            == {
                "auth0_client.synthetic",
                "auth0_client_credentials.synthetic",
            },
            "plan_resource_scope",
        )
        for change in changes:
            require(
                mapping(mapping(change).get("change")).get("actions") == ["create"],
                "plan_two_creates",
            )
    elif command == "output":
        require(value == {}, "root_output_forbidden")


def run_engine(configuration: Record) -> int:
    """Private, closed command admission followed by an owned tracing barrier."""
    case = choice(configuration["case_id"], CASE_IDS)
    command = choice(
        configuration["command_id"], (*COMMAND_IDS, "ipc_probe", "stubborn")
    )
    require(configuration["mode"] == "engine", "engine_mode")
    expected_environment = {
        "PATH",
        "HOME",
        "TMPDIR",
        "LANG",
        "TF_IN_AUTOMATION",
        "TF_INPUT",
        "CHECKPOINT_DISABLE",
        "TF_CLI_CONFIG_FILE",
        "TF_DATA_DIR",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "TF_VAR_domain",
        "TF_VAR_provisioning_token",
        "TF_VAR_login_secret",
    }
    if command in ("ipc_probe", "stubborn"):
        require(
            case == ("Q0" if command == "ipc_probe" else "Q4")
            and set(os.environ) == {"PATH", "LANG"},
            "probe_environment",
        )
    else:
        require(
            case in ("Q1", "Q2") and set(os.environ) == expected_environment,
            "engine_environment",
        )
    require(os.getuid() == 1000 and os.getgid() == 1000, "engine_nonadministrator")
    os.chdir("/evidence/outputs/work")
    for descriptor in (3, 4, 5):
        os.close(descriptor)
    if command == "stubborn":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        write_private(
            Path("/evidence/inputs/stubborn-ready.json"),
            encode({"pid": os.getpid(), "term_ignored": True}),
        )
        while True:
            signal.pause()
    libc = ctypes.CDLL(None, use_errno=True)
    require(libc.ptrace(0, 0, 0, 0) == 0, "engine_trace_barrier")
    os.kill(os.getpid(), signal.SIGSTOP)
    if command == "ipc_probe":
        result = fixed_ipc_probe(Path("/evidence/outputs/tmp"))
        os.write(1, encode(result))
        return 0
    arguments = COMMANDS[COMMAND_IDS.index(command)]
    os.execve(
        "/toolchain/bin/terraform",
        ["/toolchain/bin/terraform", *arguments],
        dict(os.environ),
    )
    raise Invalid("engine_exec_returned")


def run_case(configuration: Record) -> int:
    case = choice(configuration["case_id"], CASE_IDS)
    mode = choice(configuration["mode"], ("case", "peer", "fault"))
    run_id = string(configuration["run_id"])
    root = Path("/evidence")
    inputs = root / "inputs"
    outputs = root / "outputs"
    from artifact_scan import verify_input_inventory
    from isolation import declared_inputs, remember_input

    for name in ("work", "home", "tfdata", "capture", "journals"):
        (outputs / name).mkdir(mode=0o700)
    for alias, name in (("/tmp", "tmp"), ("/dev/shm", "shm")):
        backing = outputs / name
        require(
            os.path.samestat(Path(alias).stat(), backing.stat())
            and backing.stat().st_uid == os.getuid()
            and backing.stat().st_mode & 0o777 == 0o700
            and not backing.is_symlink(),
            "persistent_tmp_identity",
        )
    for name, content in (
        ("hosts", b"127.0.0.1 localhost\n"),
        ("resolv.conf", b"# No DNS service in this namespace.\n"),
    ):
        require((inputs / name).read_bytes() == content, "initial_input_identity")
        remember_input(inputs / name)
    signal.signal(signal.SIGTERM, _stop)
    identity = native_identity()
    write_private(inputs / "isolation.json", encode(identity))
    journals = {
        owner: Journal(
            outputs / "journals" / (owner + ".jsonl"),
            run_id,
            case,
            owner,
            "owned-family",
            4,
            5,
        )
        for owner in ("server", "supervisor", "capture", "scanner")
    }
    for owner in ("supervisor", "capture", "scanner"):
        journals[owner].ready()
    canaries = generated_canaries()
    write_private(inputs / "synthetic-inputs.json", encode(cast(Record, canaries)))
    api: SyntheticAPI | None = None
    outcomes: list[JSON] = []
    artifacts: list[JSON] = []
    controls: list[JSON] = []
    counts = counters(False)
    provider_ran = False
    findings: list[JSON] = []
    result_exit = 0
    expected: list[JSON] = []
    required = {"journals/" + owner + ".jsonl" for owner in journals}
    try:
        if mode == "peer":
            require(case == "Q0", "peer_scope")
            peer = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            peer.bind(("127.0.0.1", 0))
            peer.listen(1)
            write_private(
                inputs / "peer.json",
                encode(
                    {
                        "port": peer.getsockname()[1],
                        "pid": os.getpid(),
                        "socket_inode": os.fstat(peer.fileno()).st_ino,
                    }
                ),
            )
            journals["server"].ready()
            journals["supervisor"].ready("peer")
            await_release("peer")
            peer.close()
        elif case == "Q3":
            journals["server"].ready()
            controls = detector_controls(
                inputs / "unsafe-controls",
                {"old": canaries["old"], "new": canaries["new"]},
            )
            # This fixed no-provider Q3 file is declared unsafe before creation.
            write_private(
                Path("/tmp/absolute-canary.txt"),
                (canaries["old"] + " " + canaries["new"]).encode("ascii"),
            )
            require(
                os.path.samefile(
                    "/tmp/absolute-canary.txt", outputs / "tmp/absolute-canary.txt"
                ),
                "absolute_tmp_backing",
            )
            remember_input(inputs / "unsafe-controls")
            for artifact in (inputs / "unsafe-controls").iterdir():
                remember_input(artifact)
            journals["scanner"].event(
                "artifact_checked",
                byte_count=sum(
                    integer(mapping(control)["bytes"]) for control in controls
                ),
            )
        else:
            if case == "Q0":
                peer_port = integer(configuration["peer_port"], 1)
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
                    connection.settimeout(3)
                    error = connection.connect_ex(("127.0.0.1", peer_port))
                    require(error != 0, "cross_namespace_peer_reachable")
                require(not Path("/home").exists(), "outside_sentinel_visible")
                probe = Path("/tmp/write-probe.txt")
                write_private(probe, b"task-owned write probe\n")
                write_private(
                    Path("/dev/shm/write-probe.txt"), b"task-owned shared-memory file\n"
                )
                require(
                    probe.read_bytes() == b"task-owned write probe\n"
                    and os.path.samefile(probe, outputs / "tmp/write-probe.txt"),
                    "write_probe",
                )
                for directory in ("/", "/etc", "/usr", "/dev"):
                    try:
                        write_private(
                            Path(directory) / "unexpected-write-probe", b"probe"
                        )
                    except OSError:
                        pass
                    else:
                        raise Invalid("unscanned_writable_directory")
                try:
                    with Path("/toolchain/bin/terraform").open("ab"):
                        pass
                except OSError:
                    pass
                else:
                    raise Invalid("readonly_probe_failed")
                write_private(
                    inputs / "ipc-probe.json", encode(fixed_ipc_probe(outputs / "tmp"))
                )
            api = SyntheticAPI(inputs, journals["server"], canaries, case == "Q1", 5)
            api.start()
            if case == "Q4":
                require(mode == "fault", "fault_scope")
                fault = choice(
                    configuration["fault"],
                    (
                        "server_sequence",
                        "capture_loss",
                        "lifetime_overflow",
                        "stubborn",
                    ),
                )
                pid = start_fixed_engine(
                    configuration,
                    "stubborn",
                    {"PATH": "/toolchain/bin", "LANG": "C.UTF-8"},
                    1,
                    2,
                )
                ready_deadline = time.monotonic() + 3
                while not (inputs / "stubborn-ready.json").exists():
                    require(time.monotonic() < ready_deadline, "stubborn_readiness")
                    time.sleep(0.01)
                ready_record = mapping(
                    strict_json((inputs / "stubborn-ready.json").read_bytes())
                )
                require(
                    ready_record == {"pid": pid, "term_ignored": True},
                    "stubborn_identity",
                )
                remember_input(inputs / "stubborn-ready.json")
                write_private(
                    inputs / "stubborn.json", encode({"pid": pid, "term_ignored": True})
                )
                write_private(
                    Path("/tmp/abnormal-exit.txt"), b"retained after injected exit\n"
                )
                journals["supervisor"].ready("fault")
                await_release("fault")
                owner = (
                    "server"
                    if fault == "server_sequence"
                    else ("capture" if fault == "capture_loss" else "supervisor")
                )
                if fault == "server_sequence":
                    journals[owner].produced += 1
                else:
                    journals[owner].lost += 1
                journals[owner].fault("injected_" + fault)
                write_private(
                    inputs / "injected-fault.json",
                    encode(
                        {
                            "fault": fault,
                            "child_validity": "invalid",
                            "child_exit": 2,
                        }
                    ),
                )
                result_exit = 2
            elif case == "Q0":
                required.add("capture/probe.stdout")
                for owner in ("supervisor", "capture"):
                    journals[owner].ready("probe")
                capture = Capture(
                    outputs / "capture/probe.stdout",
                    journals["capture"],
                    journals["capture"].fault,
                )
                capture.start()
                journals["capture"].event("capture_ready", code="ready")
                api.command_ready("probe")
                await_release("probe")
                process_pid = start_fixed_engine(
                    configuration,
                    "ipc_probe",
                    {"PATH": "/toolchain/bin", "LANG": "C.UTF-8"},
                    capture.write_fd,
                    capture.write_fd,
                )
                capture.close_writer()
                code, traced = PluginTracer(
                    process_pid,
                    journals["supervisor"],
                    api.port,
                    time.monotonic() + 5,
                    inputs / "probe-ipc-lifetime.json",
                ).run()
                require(
                    code == 0
                    and traced["plugin_connections"] == 1
                    and traced["peak_plugin_sockets"] == 3,
                    "native_ipc_trace_probe",
                )
                capture.join()
                journals["capture"].event(
                    "capture_end",
                    byte_count=(outputs / "capture/probe.stdout").stat().st_size,
                )
            else:
                require(case in ("Q1", "Q2") and mode == "case", "engine_scope")
                for name in ("main.tf", ".terraform.lock.hcl"):
                    data = (Path("/proof/cases/fresh_basic") / name).read_bytes()
                    write_private(outputs / "work" / name, data)
                    required.add("work/" + name)
                cli = (
                    "provider_installation {\n  filesystem_mirror {\n"
                    '    path = "/toolchain/mirror"\n'
                    '    include = ["registry.terraform.io/auth0/auth0"]\n'
                    "  }\n}\ndisable_checkpoint = true\n"
                )
                write_private(inputs / "terraform.rc", cli.encode())
                (inputs / "empty-cert-dir").mkdir(mode=0o700)
                remember_input(inputs / "empty-cert-dir")
                environment = {
                    "PATH": "/toolchain/bin",
                    "HOME": str(outputs / "home"),
                    "TMPDIR": str(outputs / "tmp"),
                    "LANG": "C.UTF-8",
                    "TF_IN_AUTOMATION": "1",
                    "TF_INPUT": "0",
                    "CHECKPOINT_DISABLE": "1",
                    "TF_CLI_CONFIG_FILE": str(inputs / "terraform.rc"),
                    "TF_DATA_DIR": str(outputs / "tfdata"),
                    "SSL_CERT_FILE": str(
                        inputs / ("ca.pem" if case == "Q1" else "untrusted-ca.pem")
                    ),
                    "SSL_CERT_DIR": str(inputs / "empty-cert-dir"),
                    "TF_VAR_domain": f"127.0.0.1:{api.port}",
                    "TF_VAR_provisioning_token": canaries["token"],
                    "TF_VAR_login_secret": canaries["login_v1"],
                }
                for index, (command, arguments) in enumerate(
                    zip(COMMAND_IDS, COMMANDS, strict=True)
                ):
                    require(not STOP and not api.faults, "admission_stopped")
                    if case == "Q2" and index >= 8:
                        state = outputs / "work/terraform.tfstate"
                        if not state.exists():
                            outcomes.append(
                                {
                                    "command_id": command,
                                    "exit": None,
                                    "signal": None,
                                    "not_started": True,
                                }
                            )
                            expected.append(outcomes[-1])
                            continue
                        # This presence condition was frozen before apply.
                        Scanner(canaries).json(state.read_bytes(), state=True)
                    want = (
                        2
                        if command == "plan"
                        else (1 if case == "Q2" and command == "apply" else 0)
                    )
                    expected.append(
                        {
                            "command_id": command,
                            "exit": want,
                            "signal": None,
                            "not_started": False,
                        }
                    )
                    for owner in ("supervisor", "capture", "scanner"):
                        journals[owner].command = command
                    capture_pair = [
                        Capture(
                            outputs / "capture" / (command + suffix),
                            journals["capture"],
                            journals["capture"].fault,
                        )
                        for suffix in (".stdout", ".stderr")
                    ]
                    for suffix in (".stdout", ".stderr"):
                        required.add("capture/" + command + suffix)
                    if command == "plan":
                        required.add("work/initial.tfplan")
                    if command == "apply" and case == "Q1":
                        required.add("work/terraform.tfstate")
                    for capture in capture_pair:
                        capture.start()
                    journals["capture"].event("capture_ready", code="ready")
                    api.command_ready(command)
                    journals["supervisor"].ready(command)
                    await_release(command)
                    begun = time.monotonic()
                    if index >= 3:
                        provider_ran = True
                    process_pid = start_fixed_engine(
                        configuration,
                        command,
                        environment,
                        capture_pair[0].write_fd,
                        capture_pair[1].write_fd,
                    )
                    write_private(
                        inputs / (command + "-process.json"),
                        encode(
                            {
                                "pid": process_pid,
                                "command_id": command,
                                "started_ns": time.monotonic_ns(),
                                "source_commit": BASELINE,
                                "profile": PROFILE,
                            }
                        ),
                    )
                    journals["supervisor"].event("process_start", "start")
                    for capture in capture_pair:
                        capture.close_writer()
                    code, _trace = PluginTracer(
                        process_pid,
                        journals["supervisor"],
                        api.port,
                        begun + (15 if case == "Q2" and command == "apply" else 120),
                        inputs / (command + "-ipc-lifetime.json"),
                    ).run()
                    outcomes.append(
                        {
                            "command_id": command,
                            "exit": code if code >= 0 else None,
                            "signal": -code if code < 0 else None,
                            "not_started": False,
                        }
                    )
                    journals["supervisor"].event("process_end")
                    for capture in capture_pair:
                        capture.join()
                    journals["capture"].event("capture_end")
                    for suffix in (".stdout", ".stderr"):
                        required.add("capture/" + command + suffix)
                    require(code == want, "engine_exit_" + command)
                    data = (outputs / "capture" / (command + ".stdout")).read_bytes()
                    if command in ("version", "schema", "show_plan", "output"):
                        inspect_engine_document(command, data)
                    if command == "show_plan":
                        # Qualify the actual serialized plan before any mutation.
                        scanner = Scanner(canaries)
                        scanner.artifact(outputs / "work/initial.tfplan")
                        if scanner.matches:
                            raise Failure("preapply_canary_persistence")
                    if command == "apply" and case == "Q2":
                        diagnostic = (outputs / "capture/apply.stderr").read_bytes()
                        require(
                            time.monotonic() - begun < 15
                            and b"certificate signed by unknown authority" in diagnostic
                            and b"failed to verify certificate" in diagnostic,
                            "certificate_rejection_required",
                        )
                required.add("work/initial.tfplan")
                if case == "Q1":
                    required.add("work/terraform.tfstate")
                    require(
                        api.step == 6
                        and api.counts["received"] == 6
                        and api.counts["effects"] == 3
                        and api.counts["additional_received"] == 0,
                        "q1_semantics",
                    )
                    state_doc = mapping(
                        strict_json((outputs / "work/terraform.tfstate").read_bytes())
                    )
                    require(
                        len(sequence(state_doc.get("resources"))) == 2,
                        "state_resources",
                    )
                else:
                    require(
                        all(
                            api.counts[key] == 0
                            for key in ("received", "admitted", "completed", "effects")
                        )
                        and api.counts["tls_failures"] >= 1,
                        "q2_server_scope",
                    )
    except Failure as exc:
        result_exit = 1
        findings.append(str(exc))
    except (Invalid, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        result_exit = 2
        safe_failure = (
            str(exc) if isinstance(exc, Invalid) else "worker_execution_invalid"
        )
        findings.append(safe_failure)
        os.write(5, encode({"fault": safe_failure}))
    finally:
        if api is not None:
            try:
                api.stop()
                counts.update(api.counts)
            except (Invalid, OSError):
                result_exit = 2
                findings.append("server_finalization_invalid")
        elif not journals["server"].closed:
            journals["server"].seal()
        for owner in ("supervisor", "capture"):
            try:
                journals[owner].seal()
            except (Invalid, OSError):
                result_exit = 2
        try:
            verify_input_inventory(inputs, declared_inputs())
            scanner = Scanner(canaries)
            artifacts = scanner.inventory(
                outputs, required, Path("/toolchain"), unsafe_tmp=case == "Q3"
            )
            if scanner.matches:
                result_exit = 1 if result_exit == 0 else result_exit
                findings.append("forbidden_canary_persistence")
            journals["scanner"].event("artifact_checked", byte_count=scanner.case_bytes)
            journals["scanner"].seal()
        except (Invalid, OSError, UnicodeError) as exc:
            result_exit = 2
            findings.append(
                str(exc) if isinstance(exc, Invalid) else "artifact_invalid"
            )
            if not journals["scanner"].closed:
                journals["scanner"].seal()
        # Scanner's own final journal is checked after its seal by the outer owner.
        if provider_ran:
            counts.update({"attempted": None, "retries": None, "redirects": None})
        result: Record = {
            "case_id": case,
            "exit": result_exit,
            "provider_ran": provider_ran,
            "actual_exit": outcomes,
            "expected_exit": expected,
            "counts": counts,
            "findings": findings,
            "artifacts": artifacts,
            "controls": controls,
            "declared_inputs": declared_inputs(),
            "isolation": identity,
            "required_artifacts": [cast(JSON, name) for name in sorted(required)],
        }
        write_private(root / "result.json", encode(result))
    return result_exit


if __name__ == "__main__":
    assert _BOOT_PACKET is not None
    try:
        configuration = cast(Record, _BOOT_PACKET)
        sys.exit(
            run_engine(configuration)
            if configuration["mode"] == "engine"
            else run_case(configuration)
        )
    except (Invalid, OSError, ValueError, RuntimeError):
        sys.exit(2)
