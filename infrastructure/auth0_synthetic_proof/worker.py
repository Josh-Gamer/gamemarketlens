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

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        value: dict[str, object] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("internal_duplicate_key")
            value[key] = item
        return value

    def finite_number(value: str) -> float:
        import math

        number = float(value)
        if not math.isfinite(number):
            raise ValueError("internal_nonfinite_number")
        return number

    packet = cast(
        dict[str, object],
        json.loads(
            raw,
            object_pairs_hook=unique_pairs,
            parse_float=finite_number,
            parse_constant=finite_number,
        ),
    )
    if not isinstance(packet, dict):
        raise TypeError("internal_packet_object")
    expected_keys = {
        "case_id",
        "run_id",
        "mode",
        "source_hashes",
        "peer_port",
        "fault",
        "command_id",
    }
    if "suite" in packet:
        expected_keys.update(("suite", "evidence_profile", "checkpoint_id"))
    if packet.get("suite") in (
        "secret-response-c5-blackbox",
        "client-key-material-b2-blackbox",
        "client-configured-removal-b2-blackbox",
    ):
        expected_keys.add("stage_id")
        expected_keys.add(
            "b2u_selector"
            if packet.get("suite") == "client-configured-removal-b2-blackbox"
            and packet.get("case_id") in ("B2UP", "B2UH")
            else "b2_selector"
            if packet.get("suite") == "client-key-material-b2-blackbox"
            and packet.get("case_id") in ("B2M", "B2P", "B2S", "B2C", "B2H")
            else "variant"
        )
    if set(packet) != expected_keys:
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
    except (OSError, ValueError, RuntimeError, TypeError):
        sys.exit(2)

from artifact_scan import Scanner, detector_controls
from contract import (
    COMMAND_IDS,
    COMMANDS,
    JSON,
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
    """Private fixed command and exact selected environment, then tracing."""
    from contract import (
        C5_CASES,
        c5_command,
        lifecycle_command,
        packet_suite,
        require_native_provider,
    )

    require_native_provider()
    suite = packet_suite(configuration)
    case = choice(configuration["case_id"], suite.cases)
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
    from contract import B2_CASES, B2U_CASES, b2_command, b2u_command

    key_cases = B2U_CASES if suite.b2u else B2_CASES
    if case in key_cases:
        b2_row = (b2u_command if suite.b2u else b2_command)(
            configuration["checkpoint_id"]
        )
        values_b2 = mapping(
            strict_json(Path("/evidence/inputs/synthetic-inputs.json").read_bytes())
        )
        canaries_b2 = {key: string(value) for key, value in values_b2.items()}
        endpoint_b2 = mapping(
            strict_json(Path("/evidence/inputs/endpoint.json").read_bytes())
        )
        ca_b2 = Path("/evidence/inputs/ca.pem").read_text("ascii")
        require(
            dict(os.environ)
            == (
                b2u_environment(
                    b2_row.checkpoint,
                    integer(endpoint_b2["port"], 1),
                    ca_b2,
                    canaries_b2,
                )
                if suite.b2u
                else b2_environment(
                    case, integer(endpoint_b2["port"], 1), ca_b2, canaries_b2
                )
            ),
            "b2_engine_environment",
        )
        require(
            (
                Path("/evidence/inputs/checkpoints")
                / b2_row.checkpoint
                / "input-binding.json"
            ).is_file(),
            "b2_unbound_engine",
        )
        if suite.b2u:
            from contract import b2u_epoch, sha256, validate_b2u_input_binding

            inputs_b2u = Path("/evidence/inputs")
            bound = validate_b2u_input_binding(
                strict_json(
                    (
                        inputs_b2u
                        / "checkpoints"
                        / b2_row.checkpoint
                        / "input-binding.json"
                    ).read_bytes()
                ),
                case,
            )
            generation, previous_generation = b2u_generation(
                inputs_b2u, b2_row.checkpoint, ca_b2, canaries_b2
            )
            require(
                bound["source_hashes"] == configuration["source_hashes"]
                and bound["input_epoch"] == b2u_epoch(b2_row.checkpoint)
                and bound["configuration_sha256"] == sha256(generation)
                and bound["previous_generation_sha256"] == previous_generation
                and os.environ["TF_VAR_b2_encryption_config"]
                == generation.decode("ascii").removesuffix("\n"),
                "b2u_engine_generation_binding",
            )
    elif case == "LC" or case in C5_CASES:
        row = (
            c5_command(configuration["checkpoint_id"])
            if case in C5_CASES
            else lifecycle_command(configuration["checkpoint_id"])
        )
        values = mapping(
            strict_json(Path("/evidence/inputs/synthetic-inputs.json").read_bytes())
        )
        canaries = {key: string(value) for key, value in values.items()}
        endpoint = mapping(
            strict_json(Path("/evidence/inputs/endpoint.json").read_bytes())
        )
        environment = c5_environment if case in C5_CASES else lifecycle_environment
        require(
            dict(os.environ)
            == environment(row.stage, integer(endpoint["port"], 1), canaries),
            "lifecycle_engine_environment",
        )
        require(
            (
                Path("/evidence/inputs/checkpoints")
                / row.checkpoint
                / "input-binding.json"
            ).is_file(),
            "lifecycle_unbound_engine",
        )
    elif command in ("ipc_probe", "stubborn"):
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
    arguments = (
        (b2u_command if suite.b2u else b2_command)(
            configuration["checkpoint_id"]
        ).arguments
        if case in key_cases
        else c5_command(configuration["checkpoint_id"]).arguments
        if case in C5_CASES
        else lifecycle_command(configuration["checkpoint_id"]).arguments
        if case == "LC"
        else COMMANDS[COMMAND_IDS.index(command)]
    )
    os.execve(
        "/toolchain/bin/terraform",
        ["/toolchain/bin/terraform", *arguments],
        dict(os.environ),
    )
    raise Invalid("engine_exec_returned")


def b2u_generation(
    inputs: Path,
    checkpoint: str,
    ca_certificate: str,
    canaries: dict[str, str],
) -> tuple[bytes, str | None]:
    """Read the live immutable generation selected by the complete checkpoint."""
    from contract import B2U_CHECKPOINT_CASES, b2u_epoch, sha256
    from synthetic_api import b2u_configuration

    epoch = b2u_epoch(checkpoint)
    case = B2U_CHECKPOINT_CASES[checkpoint]

    def read_generation(number: int, expected: bytes) -> bytes:
        path = inputs / f"b2u-configuration-{number}.json"
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            require(
                stat.S_ISREG(before.st_mode)
                and before.st_nlink == 1
                and before.st_uid == os.getuid()
                and stat.S_IMODE(before.st_mode) == 0o600
                and before.st_size <= 65536,
                "b2u_generation_private_identity",
            )
            raw = stream.read(65537)
            after = os.fstat(stream.fileno())
        require(
            raw == expected
            and len(raw) == before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns
            and before.st_ctime_ns == after.st_ctime_ns
            and os.path.samestat(after, path.lstat()),
            "b2u_generation_original_changed",
        )
        return raw

    original = read_generation(
        0, encode(b2u_configuration(case, ca_certificate, canaries))
    )
    if epoch == 0:
        require(
            not os.path.lexists(inputs / "b2u-configuration-1.json"),
            "b2u_generation_published_before_seal",
        )
        return original, None
    return read_generation(1, b"null\n"), sha256(original)


def b2_environment(
    case: str, port: int, ca_certificate: str, canaries: dict[str, str]
) -> dict[str, str]:
    """Retain the original B2 environment and configuration selector."""
    return _key_material_environment(case, port, ca_certificate, canaries)


def b2u_environment(
    checkpoint: str, port: int, ca_certificate: str, canaries: dict[str, str]
) -> dict[str, str]:
    """Derive the fixed configuration epoch from the complete checkpoint map."""
    from contract import b2u_command

    case = b2u_command(checkpoint).case_id
    return _key_material_environment(
        case, port, ca_certificate, canaries, checkpoint=checkpoint
    )


def _key_material_environment(
    case: str,
    port: int,
    ca_certificate: str,
    canaries: dict[str, str],
    *,
    checkpoint: str | None = None,
) -> dict[str, str]:
    """Exactly fourteen keys with one source-selected non-ephemeral variable."""
    import re

    from contract import b2_channel_roles, b2u_channel_roles, b2u_command, b2u_epoch
    from synthetic_api import b2_configuration, b2u_configuration

    roles = b2_channel_roles(case) if checkpoint is None else b2u_channel_roles(case)
    require(
        checkpoint is None or b2u_command(checkpoint).case_id == case,
        "b2u_environment_owner",
    )
    require(type(port) is int and 0 < port < 65536, "b2_environment_port")
    require(
        set(canaries) == set(roles)
        and len(set(canaries.values())) == len(canaries)
        and all(
            re.fullmatch("gmi_" + name + "_[0-9a-f]{48}", value) is not None
            for name, value in canaries.items()
        ),
        "b2_environment_channels",
    )
    return {
        "PATH": "/toolchain/bin",
        "HOME": "/evidence/outputs/home",
        "TMPDIR": "/evidence/outputs/tmp",
        "LANG": "C.UTF-8",
        "TF_IN_AUTOMATION": "1",
        "TF_INPUT": "0",
        "CHECKPOINT_DISABLE": "1",
        "TF_CLI_CONFIG_FILE": "/evidence/inputs/terraform.rc",
        "TF_DATA_DIR": "/evidence/outputs/tfdata",
        "SSL_CERT_FILE": "/evidence/inputs/ca.pem",
        "SSL_CERT_DIR": "/evidence/inputs/empty-cert-dir",
        "TF_VAR_domain": f"127.0.0.1:{port}",
        "TF_VAR_provisioning_token": canaries["T"],
        "TF_VAR_b2_encryption_config": encode(
            b2_configuration(case, ca_certificate, canaries)
            if checkpoint is None
            else b2u_configuration(case, ca_certificate, canaries)
            if b2u_epoch(checkpoint) == 0
            else None
        )
        .decode("ascii")
        .removesuffix("\n"),
    }


def lifecycle_environment(
    stage: str, port: int, canaries: dict[str, str]
) -> dict[str, str]:
    # Compatibility retains its independently selected credential channels.
    from contract import lifecycle_input

    channel, marker = lifecycle_input(stage)
    require(type(port) is int and 0 < port < 65536, "lifecycle_port")
    require(
        set(canaries)
        == {"token", "initial_secret", "login_v1", "same_marker_changed", "login_v2"}
        and len(set(canaries.values())) == 5,
        "lifecycle_canary_channels",
    )
    key = {"V1": "login_v1", "D": "same_marker_changed", "V2": "login_v2"}[channel]
    return _credential_environment(port, canaries["token"], canaries[key], marker)


def c5_environment(stage: str, port: int, canaries: dict[str, str]) -> dict[str, str]:
    import re

    from contract import c5_input

    channel, marker = c5_input(stage)
    require(type(port) is int and 0 < port < 65536, "c5_port")
    require(
        set(canaries) == {"token", "initial_secret", "login_v1", "login_v2"}
        and len(set(canaries.values())) == 4
        and all(
            re.fullmatch("gmi_" + name + "_[0-9a-f]{48}", value) is not None
            for name, value in canaries.items()
        ),
        "c5_canary_channels",
    )
    key = "login_v2" if channel == "V2" else "login_v1"
    return _credential_environment(port, canaries["token"], canaries[key], marker)


def _credential_environment(
    port: int, token: str, login: str, marker: int
) -> dict[str, str]:
    """The exact fifteen inherited keys; callers select only source-owned inputs."""
    return {
        "PATH": "/toolchain/bin",
        "HOME": "/evidence/outputs/home",
        "TMPDIR": "/evidence/outputs/tmp",
        "LANG": "C.UTF-8",
        "TF_IN_AUTOMATION": "1",
        "TF_INPUT": "0",
        "CHECKPOINT_DISABLE": "1",
        "TF_CLI_CONFIG_FILE": "/evidence/inputs/terraform.rc",
        "TF_DATA_DIR": "/evidence/outputs/tfdata",
        "SSL_CERT_FILE": "/evidence/inputs/ca.pem",
        "SSL_CERT_DIR": "/evidence/inputs/empty-cert-dir",
        "TF_VAR_domain": f"127.0.0.1:{port}",
        "TF_VAR_provisioning_token": token,
        "TF_VAR_login_secret": login,
        "TF_VAR_credential_version": str(marker),
    }


def run_lifecycle_commands(
    configuration: Record,
    inputs: Path,
    outputs: Path,
    journals: dict[str, Journal],
    api: SyntheticAPI,
    canaries: dict[str, str],
    outcomes: list[JSON],
    expected: list[JSON],
    required: set[str],
    progress: Record,
) -> None:
    from artifact_scan import (
        bind_saved_c5_apply,
        bind_saved_lifecycle_apply,
        c5_plan_document,
        c5_state_document,
        lifecycle_plan_document,
        lifecycle_state_document,
        state_binding,
        verify_registry,
    )
    from contract import (
        B2_CHECKPOINT_IDS,
        B2_COMMANDS,
        B2U_CHECKPOINT_CASES,
        B2U_CHECKPOINT_IDS,
        B2U_COMMANDS,
        C5_CHECKPOINT_IDS,
        C5_COMMANDS,
        CHECKPOINT_IDS,
        LIFECYCLE_COMMANDS,
        LIFECYCLE_FIXTURES,
        PRODUCERS,
        B2Command,
        C5Command,
        LifecycleCommand,
        c5_input,
        digest,
        lifecycle_input,
        packet_suite,
        sha256,
        validate_input_binding,
    )
    from isolation import declared_registry, input_checkpoint, remember_input
    from synthetic_api import B2API, C5API, LifecycleAPI

    require(isinstance(api, LifecycleAPI), "lifecycle_service_owner")
    assert isinstance(api, LifecycleAPI)
    suite = packet_suite(configuration)
    case = string(configuration["case_id"])
    is_c5 = isinstance(api, C5API)
    is_b2 = isinstance(api, B2API)
    is_b2u = suite.b2u and is_b2
    require(
        not is_c5 or suite.c5 or (suite.key_material and case == "C5C"),
        "c5_command_profile",
    )
    require(not is_b2 or suite.key_material, "b2_command_profile")
    commands: tuple[B2Command | C5Command | LifecycleCommand, ...] = (
        tuple(
            row
            for row in (B2U_COMMANDS if is_b2u else B2_COMMANDS)
            if row.case_id == case
        )
        if is_b2
        else tuple(row for row in C5_COMMANDS if row.case_id == case)
        if is_c5
        else LIFECYCLE_COMMANDS
    )
    checkpoints = (
        tuple(item for item in B2U_CHECKPOINT_IDS if B2U_CHECKPOINT_CASES[item] == case)
        if is_b2u
        else tuple(item for item in B2_CHECKPOINT_IDS if item.startswith(case))
        if is_b2
        else tuple(item for item in C5_CHECKPOINT_IDS if item.startswith(case))
        if is_c5
        else CHECKPOINT_IDS
    )
    initial = case + "0" if is_c5 or is_b2 else "LC0"
    first_stage = "B" if is_c5 or is_b2 else "LC1"
    first_apply = (
        case + "_B_08" if is_b2 else case + "_B_apply" if is_c5 else "LC1_apply"
    )
    update_apply = case + "_U_apply" if is_c5 else "LC5_apply"
    checkpoint_folder = "b2" if is_b2 else "c5" if is_c5 else "lifecycle"
    input_for_stage = c5_input if is_c5 else lifecycle_input
    environment_for_stage = c5_environment if is_c5 else lifecycle_environment
    plan_document = c5_plan_document if is_c5 else lifecycle_plan_document
    state_document = c5_state_document if is_c5 else lifecycle_state_document
    work = outputs / "work"
    state_path = work / "terraform.tfstate"
    fixture = Path("/proof/cases") / (
        "client_key_material" if is_b2 else "credential_lifecycle"
    )
    for name in ("main.tf", ".terraform.lock.hcl"):
        write_private(work / name, (fixture / name).read_bytes())
        required.add("work/" + name)
    write_private(
        inputs / "terraform.rc",
        (
            b"provider_installation {\n  filesystem_mirror {\n"
            b'    path = "/toolchain/mirror"\n'
            b'    include = ["registry.terraform.io/auth0/auth0"]\n'
            b"  }\n}\ndisable_checkpoint = true\n"
        ),
    )
    for name in ("empty-cert-dir", "checkpoints"):
        (inputs / name).mkdir(mode=0o700)
        remember_input(inputs / name)
    (outputs / checkpoint_folder).mkdir(mode=0o700)
    if is_b2:
        assert isinstance(api, B2API)
        write_private(
            inputs
            / ("b2u-configuration-0.json" if is_b2u else "b2-configuration.json"),
            encode(api.configuration),
        )
    previous_registry = declared_registry()
    plans: Record = {}
    stage_started = time.monotonic()
    previous_stage = first_stage
    backup_hash: str | None = None
    previous_checkpoint = initial
    b2_state_stage: str | None = None
    b2_baseline: Record | None = None
    b2_previous_resource: Record | None = None
    b2_schema: Record | None = None
    b2_plan_resources: dict[str, Record] = {}
    checkpoint_seals: dict[str, str] = {}

    def read_b2_state(
        checkpoint: str, state_stage: str | None, *, incomplete: bool = False
    ) -> Record:
        from artifact_scan import b2_live_state_binding, b2u_live_state_binding

        require(is_b2 and (not incomplete or is_b2u), "b2_state_reader_scope")
        if is_b2u:
            return b2u_live_state_binding(
                outputs,
                case,
                checkpoint,
                state_stage,
                api.binding(),
                incomplete=incomplete,
            )
        return b2_live_state_binding(
            outputs, case, checkpoint, state_stage, api.binding()
        )

    def b2_state_bytes(binding: Record) -> tuple[bytes | None, bytes | None]:
        from artifact_scan import verify_snapshot_copy

        originals: list[bytes | None] = []
        for name, key in (
            ("terraform.tfstate", "state_sha256"),
            ("terraform.tfstate.backup", "backup_sha256"),
        ):
            path = work / name
            expected_hash = binding[key]
            if expected_hash is None:
                require(not os.path.lexists(path), "b2_absent_state_changed")
                originals.append(None)
            else:
                content = path.read_bytes()
                require(sha256(content) == expected_hash, "b2_state_binding_changed")
                verify_snapshot_copy(path, expected_hash, len(content))
                originals.append(content)
        return originals[0], originals[1]

    def bind(checkpoint: str, stage: str, plan_hash: str | None) -> Record:
        input_checkpoint(checkpoint)
        folder = inputs / "checkpoints" / checkpoint
        folder.mkdir(mode=0o700)
        remember_input(folder)
        hashes = mapping(configuration["source_hashes"])
        if is_b2:
            from contract import (
                B2_CONFIG_KINDS,
                B2_FIXTURES,
                b2_channel_roles,
                b2u_channel_roles,
                b2u_epoch,
                validate_b2_input_binding,
                validate_b2u_input_binding,
            )

            assert isinstance(api, B2API)
            epoch = b2u_epoch(checkpoint) if is_b2u else 0
            previous_generation: str | None = None
            if is_b2u:
                if checkpoint == case + "_U_01":
                    predecessor_ref = "checkpoints/" + case + "_N_05/manifest.json"
                    require(
                        previous_checkpoint == case + "_N_05"
                        and predecessor_ref in checkpoint_seals
                        and not os.path.lexists(inputs / "b2u-configuration-1.json"),
                        "b2u_generation_requires_n05_seal",
                    )
                    write_private(inputs / "b2u-configuration-1.json", b"null\n")
                    from contract import sync_directory

                    sync_directory(inputs)
                configuration_bytes, previous_generation = b2u_generation(
                    inputs, checkpoint, api.ca_certificate, canaries
                )
            else:
                configuration_bytes = (inputs / "b2-configuration.json").read_bytes()
                require(
                    configuration_bytes == encode(api.configuration),
                    "b2_configuration_original_changed",
                )
            value = (
                validate_b2u_input_binding if is_b2u else validate_b2_input_binding
            )(
                {
                    "source_hashes": hashes,
                    "fixture_sha256": hashes[B2_FIXTURES[0]],
                    "lock_sha256": hashes[B2_FIXTURES[1]],
                    "regular_inputs_manifest_sha256": sha256(encode(previous_registry)),
                    "configuration_sha256": sha256(configuration_bytes),
                    "configuration_origin": (
                        "removed_configuration"
                        if epoch == 1
                        else "configured_hazard"
                        if case == "B2UH"
                        else "public_configuration"
                    )
                    if is_b2u
                    else B2_CONFIG_KINDS[case],
                    "public_material_refs": {
                        "server_certificate": case + "/inputs/server.pem",
                        "ca_certificate": case + "/inputs/ca.pem",
                    },
                    "channel_roles": (
                        b2u_channel_roles if is_b2u else b2_channel_roles
                    )(case),
                    "input_epoch": epoch,
                    **(
                        {
                            "generation_ref": f"inputs/b2u-configuration-{epoch}.json",
                            "previous_generation_sha256": previous_generation,
                        }
                        if is_b2u
                        else {}
                    ),
                },
                case,
            )
        else:
            channel, marker = input_for_stage(stage)
            value = validate_input_binding(
                {
                    "registry_sha256": sha256(encode(previous_registry)),
                    "token_channel": "T",
                    "login_channel": channel,
                    "marker": marker,
                    "domain_ref": "synthetic-endpoint",
                    "hcl_sha256": hashes[LIFECYCLE_FIXTURES[0]],
                    "lock_sha256": hashes[LIFECYCLE_FIXTURES[1]],
                    "plan_sha256": plan_hash,
                },
                stage,
                c5=is_c5,
            )
        require(
            sha256((work / "main.tf").read_bytes())
            == value["fixture_sha256" if is_b2 else "hcl_sha256"]
            and sha256((work / ".terraform.lock.hcl").read_bytes())
            == value["lock_sha256"],
            "lifecycle_fixture_changed",
        )
        write_private(folder / "input-binding.json", encode(value))
        return value

    def barrier(
        checkpoint: str,
        binding: Record,
        before: Record,
        after: Record | None,
        service_before: Record,
        command_records: list[JSON],
        *,
        operation_failed: bool = False,
        primary_safe_code: str | None = None,
        evidence_invalid: bool = False,
    ) -> None:
        nonlocal previous_registry
        require(not evidence_invalid or is_b2, "b2_invalid_checkpoint_scope")
        require(not operation_failed or is_c5 or is_b2, "checkpoint_failure_profile")
        require(primary_safe_code is None or is_b2, "b2_primary_cause_scope")
        registry = verify_registry(
            inputs, declared_registry(), case, c5=suite.c5, b2=suite.b2, b2u=suite.b2u
        )
        require(
            not api.faults
            and not api.connections
            and not any(thread.is_alive() for thread in api.threads),
            "lifecycle_barrier_live_service",
        )
        required.add(checkpoint_folder + "/" + checkpoint + ".json")
        body: Record = {
            "checkpoint_id": checkpoint,
            "input_binding": binding,
            "starting_state": before,
            "ending_state": after,
            "service_before": service_before,
            "service_after": api.binding(),
            "commands": command_records,
            "previous_registry": previous_registry,
            "registry": registry,
            "plans": dict(plans),
            "required_artifacts": [cast(JSON, name) for name in sorted(required)],
            "provider_ran": progress["provider_ran"],
        }
        if is_c5:
            assert isinstance(api, C5API)
            body.update(
                {
                    "response_observations": [
                        item
                        for item in api.response_observations
                        if item["checkpoint_id"] == checkpoint
                    ],
                    "operation_result": "fail" if operation_failed else "pass",
                    "completion_state": "stopped" if operation_failed else "complete",
                }
            )
        if is_b2:
            assert isinstance(api, B2API)
            body.update(
                {
                    "response_observations": [
                        item
                        for item in api.response_observations
                        if item["command_id"] == checkpoint
                    ],
                    "operation_result": (
                        "unexpected"
                        if is_b2u and operation_failed
                        else "blocked"
                        if evidence_invalid
                        else "unexpected"
                        if operation_failed
                        else "expected"
                    ),
                    "completion_state": (
                        "stopped"
                        if operation_failed or evidence_invalid
                        else "complete"
                    ),
                    "evidence_validity": "invalid" if evidence_invalid else "valid",
                    "primary_safe_code": primary_safe_code,
                }
            )
        encoded = encode(body)
        write_private(outputs / checkpoint_folder / (checkpoint + ".json"), encoded)
        for owner in PRODUCERS:
            journals[owner].frozen_prefix()
        journals["scanner"].event("artifact_checked", byte_count=len(encoded))
        reply = packet()
        disposition = "blocked" if "blocked" in reply else "sealed"
        mapping(
            reply,
            (disposition, "manifest_sha256", "registry_sha256")
            + (("validity", "primary_safe_code") if is_b2 else ()),
        )
        if is_b2:
            from contract import reference

            choice(reply["validity"], ("valid", "invalid"))
            if reply["primary_safe_code"] is not None:
                reference(reply["primary_safe_code"])
            require(
                disposition != "sealed"
                or (
                    reply["validity"] == "valid" and reply["primary_safe_code"] is None
                ),
                "b2_sealed_reply_disposition",
            )
        require(
            reply[disposition] == checkpoint
            and reply["registry_sha256"] == sha256(encode(registry)),
            "lifecycle_outer_seal",
        )
        digest(reply["manifest_sha256"])
        require(
            verify_registry(
                inputs,
                declared_registry(),
                case,
                c5=suite.c5,
                b2=suite.b2,
                b2u=suite.b2u,
            )
            == registry,
            "lifecycle_input_changed_during_seal",
        )
        previous_registry = registry
        require(
            not STOP and not api.faults and time.monotonic() - stage_started <= 300,
            "lifecycle_stage_deadline",
        )
        if disposition == "blocked":
            if is_b2:
                outer_code = reply["primary_safe_code"]
                code = primary_safe_code or (
                    string(outer_code)
                    if outer_code is not None
                    else "b2_checkpoint_rejected"
                )
                if reply["validity"] == "invalid" or after is None:
                    raise Invalid(code)
                raise Failure(code)
            if is_c5 and after is None:
                raise Invalid("c5_evidence_incomplete")
            raise Failure(
                "c5_operation_mismatch"
                if is_c5 and operation_failed
                else "c5_normal_output_match"
                if is_c5
                else "lifecycle_checkpoint_forbidden_persistence"
            )
        checkpoint_seals["checkpoints/" + checkpoint + "/manifest.json"] = digest(
            reply["manifest_sha256"]
        )

    absent = read_b2_state(initial, None) if is_b2 else state_binding(state_path)
    service_absent = api.binding()
    require(
        (absent["state_ref"] is None if is_b2 else absent["exists"] is False)
        and service_absent["exists"] is False
        and not list(work.glob("*.tfplan"))
        and not (work / "terraform.tfstate.backup").exists(),
        "lc0_preconditions",
    )
    barrier(
        initial, bind(initial, first_stage, None), absent, absent, service_absent, []
    )
    for index, row in enumerate(commands):
        require(not STOP and not api.faults, "lifecycle_admission_stopped")
        require(time.monotonic() - stage_started <= 300, "lifecycle_stage_deadline")
        if row.stage != previous_stage:
            previous_stage = row.stage
            if not is_c5 and not is_b2:
                stage_started = time.monotonic()
        checkpoint = row.checkpoint
        allow_empty = checkpoints.index(checkpoint) <= checkpoints.index(first_apply)
        before = (
            read_b2_state(previous_checkpoint, b2_state_stage)
            if is_b2
            else state_binding(state_path, allow_empty=allow_empty)
        )
        original_before, backup_before = (
            b2_state_bytes(before) if is_b2 else (None, None)
        )
        service_before = api.binding()
        stage_plan = mapping(plans[row.stage]) if row.stage in plans else None
        binding = bind(
            checkpoint,
            row.stage,
            None if stage_plan is None else digest(stage_plan["sha256"]),
        )
        if row.command == "apply":
            require(
                stage_plan is not None and row.stage != "LC3",
                "lifecycle_apply_without_plan",
            )
            assert stage_plan is not None
            path = work / string(stage_plan["path"])
            if is_b2:
                from artifact_scan import bind_saved_b2_apply, bind_saved_b2u_apply

                (bind_saved_b2u_apply if is_b2u else bind_saved_b2_apply)(
                    path,
                    stage_plan,
                    binding,
                    before,
                    service_before,
                    checkpoint,
                    checkpoint_seals,
                )
            elif is_c5:
                bind_saved_c5_apply(path, stage_plan, binding, before, row.stage, case)
            else:
                bind_saved_lifecycle_apply(path, stage_plan, binding, before, row.stage)
        folder = outputs / "capture" / row.stage
        if not folder.exists():
            folder.mkdir(mode=0o700)
        for owner in ("supervisor", "capture", "scanner"):
            journals[owner].ready(row.command, checkpoint)
        captures = [
            Capture(
                folder / (row.command + suffix),
                journals["capture"],
                journals["capture"].fault,
            )
            for suffix in (".stdout", ".stderr")
        ]
        for capture in captures:
            capture.start()
        api.open_window(checkpoint)
        journals["capture"].event("capture_ready", code="ready")
        want: Record = {
            "command_id": checkpoint,
            "exit": row.expected_exit,
            "signal": None,
            "not_started": False,
        }
        expected.append(want)
        await_release(checkpoint)
        begun = time.monotonic()
        config = dict(configuration)
        config["checkpoint_id"] = checkpoint
        if is_b2:
            assert isinstance(api, B2API)
            environment = (
                b2u_environment(checkpoint, api.port, api.ca_certificate, canaries)
                if is_b2u
                else b2_environment(case, api.port, api.ca_certificate, canaries)
            )
        else:
            environment = environment_for_stage(row.stage, api.port, canaries)
        pid = start_fixed_engine(
            config,
            row.command,
            environment,
            captures[0].write_fd,
            captures[1].write_fd,
        )
        if index >= 3:
            progress["provider_ran"] = True
        write_private(
            inputs / "checkpoints" / checkpoint / (row.command + "-process.json"),
            encode(
                {
                    "pid": pid,
                    "command_id": row.command,
                    "checkpoint_id": checkpoint,
                    "started_ns": time.monotonic_ns(),
                    "source_commit": suite.baseline,
                    "profile": suite.profile,
                }
            ),
            producer="supervisor",
        )
        journals["supervisor"].event("process_start", "start")
        for capture in captures:
            capture.close_writer()
        code, trace = PluginTracer(
            pid,
            journals["supervisor"],
            api.port,
            begun + 120,
            inputs / "checkpoints" / checkpoint / (row.command + "-ipc-lifetime.json"),
        ).run()
        outcome: Record = {
            "command_id": checkpoint,
            "exit": code if code >= 0 else None,
            "signal": -code if code < 0 else None,
            "not_started": False,
        }
        outcomes.append(outcome)
        journals["supervisor"].event("process_end")
        for capture in captures:
            capture.join()
        journals["capture"].event("capture_end")
        api.drain_window(complete=not (is_c5 or is_b2))
        require(
            (is_c5 or is_b2 or outcome == want)
            and trace["all_tracees_reaped"] is True
            and integer(trace["plugin_connections"]) <= 8
            and integer(trace["peak_plugin_sockets"]) <= 4,
            "lifecycle_engine_completion",
        )
        for suffix in (".stdout", ".stderr"):
            required.add("capture/" + row.stage + "/" + row.command + suffix)
        if is_b2:
            from artifact_scan import (
                b2_bootstrap_plan_document,
                b2_read_plan_document,
                b2_schema_document,
                b2_state_document,
                b2_state_original,
                b2_state_transition,
                b2u_bootstrap_plan_document,
                b2u_read_plan_document,
                b2u_state_document,
                b2u_state_original,
                b2u_state_transition,
                verify_snapshot_copy,
            )

            assert isinstance(api, B2API)
            next_state_stage = row.stage if row.command == "apply" else b2_state_stage
            b2_after: Record | None = None
            primary_code = (
                "b2_command_exit"
                if outcome != want
                else "b2_http_window_incomplete"
                if api.window_step != len(api.window)
                else None
            )
            semantic_codes = {
                "b2_fixed_empty_collections",
                "b2_fixed_jwt_configuration",
                "b2_signing_field_value",
                "b2_encryption_field_value",
                "b2_generated_secret_field",
                "b2_non_key_material_attribute_delta",
                "b2_original_state_instance_delta",
                "b2_read_command_state_write",
                "b2_apply_lineage_changed",
                "b2_no_change_state_generation",
                "b2_changed_state_backup_generation",
                "b2_bootstrap_backup_identity",
                "b2_non_key_material_sensitivity_delta",
                "b2_unchanged_refresh_drift",
                "b2_exact_field_drift",
                "b2_missing_field_drift",
                "b2_refresh_only_planned_actions",
                "b2_normal_plan_refreshed_values",
                "b2_normal_plan_noop_only",
                "b2_show_current_original_values",
                "b2_show_current_original_schema",
                "b2_show_saved_plan_result",
            }
            if is_b2u:
                semantic_codes.update(
                    {
                        "b2u_create_state_precondition",
                        "b2u_changed_state_required",
                        "b2u_changed_state_generation",
                        "b2u_verify_state_identity",
                        "b2u_normal_plan_exact_action",
                        "b2u_verify_plan_not_applyable",
                        "b2u_update_plan_applyable",
                    }
                )
                if primary_code is not None:
                    progress["operation_failed"] = True
            try:
                # Observe the closed actual state before judging operation
                # semantics; complete success is validated after those checks.
                b2_after = read_b2_state(
                    checkpoint, next_state_stage, incomplete=is_b2u
                )
                original_after, backup_after = b2_state_bytes(b2_after)
                if primary_code is not None:
                    raise Failure(primary_code)
                (b2u_state_transition if is_b2u else b2_state_transition)(
                    original_before,
                    original_after,
                    backup_before,
                    backup_after,
                    checkpoint if is_b2u else row.command,
                )
                baseline_attributes: Record | None = None
                if b2_baseline is not None:
                    base_resource = mapping(sequence(b2_baseline["resources"])[0])
                    base_instance = mapping(sequence(base_resource["instances"])[0])
                    baseline_attributes = mapping(base_instance["attributes"])
                current_instance: Record | None = None
                if next_state_stage is not None:
                    require(original_after is not None, "b2_state_original_required")
                    assert original_after is not None
                    current_document = (
                        b2u_state_original if is_b2u else b2_state_original
                    )(
                        original_after,
                        case,
                        next_state_stage,
                        api.certificate,
                        api.ca_certificate,
                        canaries,
                        b2_baseline,
                    )
                    current_resource = mapping(
                        sequence(current_document["resources"])[0]
                    )
                    current_instance = mapping(
                        sequence(current_resource["instances"])[0]
                    )
                    required.add("work/terraform.tfstate")
                    if backup_after is not None:
                        required.add("work/terraform.tfstate.backup")
                    if b2_baseline is None:
                        require(
                            checkpoint == first_apply, "b2_initial_state_checkpoint"
                        )
                        b2_baseline = current_document
                        baseline_attributes = mapping(current_instance["attributes"])
                data = (folder / (row.command + ".stdout")).read_bytes()
                if row.command in ("version", "output"):
                    inspect_engine_document(row.command, data)
                elif row.command == "schema":
                    b2_schema = b2_schema_document(strict_json(data))
                elif row.command == "plan":
                    require(row.stage not in plans, "b2_repeated_saved_plan")
                    path = work / row.arguments[-1].removeprefix("-out=")
                    plan_bytes = path.read_bytes()
                    require(0 < len(plan_bytes) <= 33554432, "b2_saved_plan_size")
                    verify_snapshot_copy(path, sha256(plan_bytes), len(plan_bytes))
                    required.add("work/" + path.name)
                    plans[row.stage] = {
                        "path": path.name,
                        "sha256": sha256(plan_bytes),
                        "bytes": len(plan_bytes),
                        "state": b2_after,
                        "input_binding": binding,
                        "service": api.binding(),
                        "consumed": False,
                        "plan_checkpoint_ref": "checkpoints/"
                        + checkpoint
                        + "/manifest.json",
                        "show_checkpoint_ref": None,
                        "show_sha256": None,
                    }
                elif row.command == "show_plan":
                    require(stage_plan is not None, "b2_show_without_saved_plan")
                    assert stage_plan is not None
                    domain = f"127.0.0.1:{api.port}"
                    if row.stage == "B":
                        require(b2_schema is not None, "b2_bootstrap_schema_required")
                        assert b2_schema is not None
                        b2_plan_resources[row.stage] = (
                            b2u_bootstrap_plan_document
                            if is_b2u
                            else b2_bootstrap_plan_document
                        )(
                            strict_json(data),
                            case,
                            api.ca_certificate,
                            canaries,
                            domain,
                            b2_schema,
                        )
                    else:
                        require(
                            b2_previous_resource is not None
                            and baseline_attributes is not None,
                            "b2_read_plan_predecessor_required",
                        )
                        assert (
                            b2_previous_resource is not None
                            and baseline_attributes is not None
                        )
                        b2_plan_resources[row.stage] = (
                            b2u_read_plan_document if is_b2u else b2_read_plan_document
                        )(
                            strict_json(data),
                            case,
                            row.stage,
                            api.certificate,
                            api.ca_certificate,
                            canaries,
                            b2_previous_resource,
                            baseline_attributes,
                            domain,
                        )
                    stage_plan["show_checkpoint_ref"] = (
                        "checkpoints/" + checkpoint + "/manifest.json"
                    )
                    stage_plan["show_sha256"] = sha256(data)
                elif row.command == "show_state":
                    require(
                        current_instance is not None, "b2_show_without_current_state"
                    )
                    assert current_instance is not None
                    shown_resource = (
                        b2u_state_document if is_b2u else b2_state_document
                    )(
                        strict_json(data),
                        case,
                        row.stage,
                        api.certificate,
                        api.ca_certificate,
                        canaries,
                        baseline_attributes,
                    )
                    require(
                        encode(shown_resource["values"])
                        == encode(current_instance["attributes"]),
                        "b2_show_current_original_values",
                    )
                    require(
                        shown_resource["schema_version"]
                        == current_instance["schema_version"],
                        "b2_show_current_original_schema",
                    )
                    if row.stage != "B":
                        require(
                            row.stage in b2_plan_resources
                            and encode(shown_resource)
                            == encode(b2_plan_resources[row.stage]),
                            "b2_show_saved_plan_result",
                        )
                    b2_previous_resource = shown_resource
                if is_b2u:
                    from contract import validate_b2u_state_binding

                    validate_b2u_state_binding(b2_after, case)
            except (Invalid, Failure, OSError) as b2_failure:
                failure_code = (
                    "b2_original_io"
                    if isinstance(b2_failure, OSError)
                    else str(b2_failure)
                )
                invalid_evidence = (
                    isinstance(b2_failure, OSError)
                    or isinstance(b2_failure, Invalid)
                    and failure_code not in semantic_codes
                )
                known_operation_failure = (
                    primary_code is not None or not invalid_evidence
                )
                if is_b2u and known_operation_failure:
                    progress["operation_failed"] = True
                barrier(
                    checkpoint,
                    binding,
                    before,
                    b2_after,
                    service_before,
                    [{"expected": want, "actual": outcome}],
                    operation_failed=known_operation_failure if is_b2u else True,
                    primary_safe_code=primary_code or failure_code,
                    evidence_invalid=invalid_evidence,
                )
                if invalid_evidence:
                    raise Invalid(primary_code or failure_code) from b2_failure
                raise Failure(primary_code or failure_code) from b2_failure
            assert b2_after is not None
            barrier(
                checkpoint,
                binding,
                before,
                b2_after,
                service_before,
                [{"expected": want, "actual": outcome}],
            )
            previous_checkpoint = checkpoint
            b2_state_stage = next_state_stage
            continue
        if is_c5 and (outcome != want or api.window_step != len(api.window)):
            # Retain partial state originals even when they cannot satisfy the
            # complete two-resource binding grammar; never invent an empty state.
            failed_state: Record | None
            try:
                failed_state = state_binding(state_path, allow_empty=True)
            except (Invalid, OSError, ValueError):
                failed_state = None
            barrier(
                checkpoint,
                binding,
                before,
                failed_state,
                service_before,
                [{"expected": want, "actual": outcome}],
                operation_failed=True,
            )
            raise Failure("c5_operation_mismatch")
        try:
            data = (folder / (row.command + ".stdout")).read_bytes()
            if row.command in ("version", "schema", "output"):
                inspect_engine_document(row.command, data)
            if row.command == "show_plan":
                plan_document(data, row.stage)
            elif row.command == "show_state":
                state_document(data, row.stage)
            after = state_binding(
                state_path, allow_empty=allow_empty and row.command != "apply"
            )
            if checkpoints.index(checkpoint) >= checkpoints.index(first_apply):
                require(
                    after["format"] == "tfstate_v4", "lifecycle_required_resource_state"
                )
            if row.command == "plan":
                require(row.stage not in plans, "lifecycle_repeated_plan")
                path = work / row.arguments[-1].removeprefix("-out=")
                require(path.is_file(), "lifecycle_missing_saved_plan")
                required.add("work/" + path.name)
                plans[row.stage] = {
                    "path": path.name,
                    "sha256": sha256(path.read_bytes()),
                    "bytes": path.stat().st_size,
                    "state": after,
                    "input_binding": binding,
                    "consumed": False,
                    "never_consumable": row.stage == "LC3",
                }
            if after["format"] == "tfstate_v4":
                wanted_marker = (
                    2
                    if checkpoints.index(checkpoint) >= checkpoints.index(update_apply)
                    else 1
                )
                require(after["marker"] == wanted_marker, "lifecycle_state_marker")
                required.add("work/terraform.tfstate")
                if before["format"] == "tfstate_v4":
                    require(
                        before["lineage"] == after["lineage"]
                        and integer(after["serial"]) >= integer(before["serial"]),
                        "lifecycle_state_lineage",
                    )
                    if before["sha256"] != after["sha256"]:
                        require(
                            integer(after["serial"]) > integer(before["serial"]),
                            "lifecycle_state_serial",
                        )
            if row.command != "apply" and before["format"] == "tfstate_v4":
                require(before == after, "lifecycle_read_persisted_state")
            if checkpoint == update_apply:
                backup = state_binding(work / "terraform.tfstate.backup")
                require(
                    backup == before and backup["marker"] == 1,
                    "lifecycle_preapply_backup",
                )
                backup_hash = digest(backup["sha256"])
                required.add("work/terraform.tfstate.backup")
            if row.stage == "LC6":
                require(
                    state_binding(work / "terraform.tfstate.backup")["sha256"]
                    == backup_hash,
                    "lifecycle_retained_old_backup",
                )
        except Invalid as semantic_failure:
            # Only complete, parseable semantic mismatches may become negative
            # operation evidence. Parser/shape/identity/observation faults keep
            # their Invalid meaning and never acquire a clear omission result.
            semantic_codes = {
                "c5_plan_actions",
                "c5_normal_plan_not_noop",
                "c5_refresh_only_changes",
                "c5_update_before_marker",
                "c5_update_marker_only",
                "c5_planned_credentials",
                "c5_planned_marker",
                "lifecycle_state_marker",
                "lifecycle_state_lineage",
                "lifecycle_state_serial",
                "lifecycle_read_persisted_state",
                "lifecycle_preapply_backup",
                "lifecycle_show_state_credentials",
                "lifecycle_drift_exact_delta",
                "lifecycle_unapproved_drift",
            }
            if not is_c5 or str(semantic_failure) not in semantic_codes:
                raise
            negative_state: Record | None
            try:
                negative_state = state_binding(state_path, allow_empty=True)
            except (Invalid, OSError, ValueError):
                negative_state = None
            barrier(
                checkpoint,
                binding,
                before,
                negative_state,
                service_before,
                [{"expected": want, "actual": outcome}],
                operation_failed=True,
            )
            raise Failure("c5_operation_mismatch") from semantic_failure
        barrier(
            checkpoint,
            binding,
            before,
            after,
            service_before,
            [{"expected": want, "actual": outcome}],
        )
    require(
        api.counts["received"]
        == (
            8
            if is_b2u
            else (5 if case in ("B2P", "B2H") else 4)
            if is_b2
            else 15
            if is_c5
            else 19
        )
        and api.counts["effects"] == (3 if is_b2u else 1 if is_b2 else 4)
        and (
            all(mapping(value)["consumed"] is True for value in plans.values())
            if is_c5 or is_b2
            else mapping(plans["LC3"])["consumed"] is False
        ),
        "b2_final_semantics" if is_b2 else "lifecycle_final_semantics",
    )


def run_c5(
    configuration: Record,
    inputs: Path,
    outputs: Path,
    journals: dict[str, Journal],
    api: SyntheticAPI,
    canaries: dict[str, str],
    outcomes: list[JSON],
    expected: list[JSON],
    required: set[str],
    progress: Record,
) -> None:
    """C5 admission uses the same fixed engine, trace and snapshot owners."""
    from contract import C5_CASES, packet_suite
    from synthetic_api import C5API

    suite = packet_suite(configuration)
    require(
        (
            suite.c5
            and configuration["case_id"] in C5_CASES
            or suite.key_material
            and configuration["case_id"] == "C5C"
        )
        and isinstance(api, C5API),
        "c5_worker_dispatch",
    )
    run_lifecycle_commands(
        configuration,
        inputs,
        outputs,
        journals,
        api,
        canaries,
        outcomes,
        expected,
        required,
        progress,
    )


def run_case(configuration: Record) -> int:
    from contract import (
        B2_CASES,
        B2_COMMANDS,
        B2U_CASES,
        B2U_COMMANDS,
        C5_CASES,
        C5_COMMANDS,
        packet_suite,
    )
    from isolation import configure_inputs

    suite = packet_suite(configuration)
    key_cases = B2U_CASES if suite.b2u else B2_CASES
    key_commands = B2U_COMMANDS if suite.b2u else B2_COMMANDS
    case = choice(configuration["case_id"], suite.cases)
    configure_inputs(suite, case)
    BASELINE, PROFILE = suite.baseline, suite.profile
    progress: Record = {"provider_ran": False}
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
            suite=suite,
        )
        for owner in ("server", "supervisor", "capture", "scanner")
    }
    for owner in ("supervisor", "capture", "scanner"):
        journals[owner].ready()
    canaries = (
        {
            name: "gmi_" + name + "_" + os.urandom(24).hex()
            for name in (
                "token",
                "initial_secret",
                "login_v1",
                "same_marker_changed",
                "login_v2",
            )
        }
        if case == "LC"
        else generated_canaries()
    )
    if suite.lifecycle and case == "Q3":
        canaries.update(
            {
                name: "gmi_" + name + "_" + os.urandom(24).hex()
                for name in ("same_marker_changed", "login_v2")
            }
        )
    if case in C5_CASES:
        canaries = {
            name: "gmi_" + name + "_" + os.urandom(24).hex()
            for name in ("token", "initial_secret", "login_v1", "login_v2")
        }
    if case in key_cases:
        from contract import b2_channel_roles, b2u_channel_roles

        canaries = {
            name: "gmi_" + name + "_" + os.urandom(24).hex()
            for name in (b2u_channel_roles if suite.b2u else b2_channel_roles)(case)
        }
    require(len(set(canaries.values())) == len(canaries), "distinct_canary_channels")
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
        if case == "LC" or case in C5_CASES or case in key_cases:
            from synthetic_api import B2API, C5API, LifecycleAPI

            require(mode == "case" and suite.lifecycle, "lifecycle_case_dispatch")
            api = (
                B2API(inputs, journals["server"], canaries, 5)
                if case in key_cases
                else C5API(inputs, journals["server"], canaries, 5)
                if case in C5_CASES
                else LifecycleAPI(inputs, journals["server"], canaries, 5)
            )
            api.start()
            run_commands = run_c5 if case in C5_CASES else run_lifecycle_commands
            run_commands(
                configuration,
                inputs,
                outputs,
                journals,
                api,
                canaries,
                outcomes,
                expected,
                required,
                progress,
            )
        elif mode == "peer":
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
            if suite.lifecycle:
                from artifact_scan import lifecycle_controls

                controls.extend(
                    lifecycle_controls(inputs / "unsafe-controls", canaries)
                )
            remember_input(inputs / "unsafe-controls", producer="scanner")
            for artifact in (inputs / "unsafe-controls").iterdir():
                remember_input(artifact, producer="scanner")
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
                        if suite.lifecycle:
                            journals[owner].ready(command)
                        else:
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
                        producer="supervisor",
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
            scanner = Scanner(
                canaries,
                collect_locations=case in key_cases,
                collect_spans=suite.b2u and case in key_cases,
            )
            scan_checkpoint: str | None = None
            scan_certificate: str | None = None
            if case in key_cases:
                from synthetic_api import B2API

                scan_checkpoint = (
                    string(mapping(outcomes[-1])["command_id"])
                    if outcomes
                    else case + "0"
                )
                scan_certificate = api.certificate if isinstance(api, B2API) else ""
            artifacts = scanner.inventory(
                outputs,
                required,
                Path("/toolchain"),
                unsafe_tmp=case == "Q3",
                b2_checkpoint=scan_checkpoint,
                b2_certificate=scan_certificate,
                b2u=suite.b2u and case in key_cases,
            )
            if (
                scanner.b2_unexpected_inventory_match
                if case in key_cases
                else bool(scanner.matches)
            ):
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
        if case == "LC" or case in C5_CASES or case in key_cases:
            provider_ran = progress["provider_ran"] is True
            result["provider_ran"] = provider_ran
            if provider_ran:
                counts.update({"attempted": None, "retries": None, "redirects": None})
        if case in C5_CASES or case in key_cases:
            from contract import B2Command, C5Command
            from synthetic_api import B2API, C5API

            scheduled: tuple[B2Command | C5Command, ...] = (
                tuple(row for row in key_commands if row.case_id == case)
                if case in key_cases
                else tuple(row for row in C5_COMMANDS if row.case_id == case)
            )
            expected[:] = [
                {
                    "command_id": row.checkpoint,
                    "exit": row.expected_exit,
                    "signal": None,
                    "not_started": False,
                }
                for row in scheduled
            ]
            require(
                [mapping(item)["command_id"] for item in outcomes]
                == [row.checkpoint for row in scheduled[: len(outcomes)]],
                "c5_actual_exit_prefix",
            )
            outcomes.extend(
                {
                    "command_id": row.checkpoint,
                    "exit": None,
                    "signal": None,
                    "not_started": True,
                }
                for row in scheduled[len(outcomes) :]
            )
            result["response_observations"] = (
                list(api.response_observations)
                if isinstance(api, (C5API, B2API))
                else []
            )
            result["operation_result"] = (
                ("expected" if case in key_cases else "pass")
                if result_exit == 0
                else ("unexpected" if case in key_cases else "fail")
                if result_exit == 1
                or suite.b2u
                and case in key_cases
                and progress.get("operation_failed") is True
                else "blocked"
            )
            result["completion_state"] = "complete" if result_exit == 0 else "stopped"
            if case in key_cases:
                result["evidence_validity"] = "invalid" if result_exit == 2 else "valid"
                result["primary_safe_code"] = findings[0] if findings else None
        if suite.lifecycle:
            from artifact_scan import verify_registry
            from isolation import declared_registry

            registry = declared_registry()
            verify_registry(
                inputs, registry, case, c5=suite.c5, b2=suite.b2, b2u=suite.b2u
            )
            result["input_registry"] = registry
        result_bytes = encode(result)
        write_private(root / "result.json", result_bytes)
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
