"""The sole public CLI for bounded P0-BB execution and evidence custody."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path


def _load_fixed_sources() -> None:
    sys.dont_write_bytecode = True
    if not sys.flags.isolated:
        raise RuntimeError("isolated_python_required")
    root = Path(__file__).absolute().parent
    if root.name != "auth0_synthetic_proof" or root.parent.name != "infrastructure":
        raise RuntimeError("fixed_source_owner")
    for ancestor in (root, *root.parents):
        if ancestor.is_symlink():
            raise RuntimeError("source_ancestor_symlink")
    for name in ("contract", "isolation", "artifact_scan", "synthetic_api"):
        path = root / (name + ".py")
        info = path.lstat()
        if path.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise RuntimeError("source_ownership")
        specification = importlib.util.spec_from_file_location(name, path)
        if specification is None or specification.loader is None:
            raise RuntimeError("fixed_source_loader")
        module = importlib.util.module_from_spec(specification)
        sys.modules[name] = module
        specification.loader.exec_module(module)


def main() -> int:
    import selectors
    import time
    from typing import cast

    from artifact_scan import Scanner
    from contract import (
        BUDGETS,
        CLIENT_STAGES,
        COUNTERS,
        JSON,
        RESIDUAL_GATES,
        Failure,
        Invalid,
        Record,
        check_environment,
        client_stages,
        counters,
        encode,
        integer,
        mapping,
        parse_cli,
        require,
        sequence,
        sha256,
        source_inventory,
        strict_json,
        string,
        uncertainties,
        validate_bundle,
        validate_event,
        validate_run,
        validate_summary,
    )
    from isolation import (
        PRODUCER_COVERAGE,
        OwnedNamespace,
        reconcile_journal,
        write_private,
    )

    source = Path(__file__).absolute().parent
    check_environment(dict(os.environ))
    suite, bundle, evidence = parse_cli(sys.argv[1:])
    BASELINE, PROFILE, SUITE = suite.baseline, suite.profile, suite.suite
    RUN_SCHEMA, SUMMARY_SCHEMA, CASE_IDS = (
        suite.run_schema,
        suite.summary_schema,
        suite.cases,
    )
    require(
        not evidence.is_relative_to(source.parents[1])
        and not source.is_relative_to(evidence),
        "repository_evidence_overlap",
    )
    _, bundle_hash = validate_bundle(bundle)
    hashes = source_inventory(source, suite)
    require(
        hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest()
        == "93a93f4c8af5ae6f127fb0310f923d5fab89eb7257a0b801eec2e44b3f199840",
        "qualified_interpreter",
    )
    os.umask(0o077)
    from contract import BudgetLedger, ledger_path

    budget = BudgetLedger(ledger_path(suite), suite)
    aggregate = budget.counts
    task_effect_ceiling = integer(suite.limits["effects"])
    reconciled_counts: Record = {name: 0 for name in aggregate}
    run_id = "run-" + os.urandom(12).hex()
    try:
        budget.reserve(run_id, evidence, hashes, bundle if suite.lifecycle else None)
        evidence.mkdir(mode=0o700)
    except BaseException:
        budget.close()
        raise
    write_private(
        evidence / "custody.json",
        encode(
            {
                "custodian": "Josh-Gamer",
                "retention": "seven days after independent review; extension requires explicit custodian decision",
                "automatic_deletion_scheduled": False,
                "originals_retained": True,
                "mirror_link_exception": "explicitly approved; exact authenticated read-only target only",
            }
        ),
    )
    suite_started = time.monotonic()
    results: dict[str, Record] = {}
    lifetime_records: list[JSON] = []
    all_artifacts: list[JSON] = []
    owned = cast(list[OwnedNamespace], [])
    checkpoint_records: dict[str, Record] = {}
    checkpoint_hashes: Record = {}
    sealed_registry: Record | None = None
    stage_copy_bytes: dict[str, int] = {}
    stage_scan_seconds: dict[str, float] = {}
    known_leaks: set[str] = set()

    def seal_lifecycle(instance: OwnedNamespace, delivered: list[JSON]) -> None:
        from artifact_scan import (
            copy_checkpoint_outputs,
            registry_extends,
            state_binding,
            verify_registry,
        )
        from contract import (
            CHECKPOINT_IDS,
            CHECKPOINT_SCHEMA,
            LIFECYCLE_FIXTURES,
            LIFECYCLE_WINDOWS,
            PRODUCERS,
            digest,
            lifecycle_command,
            sync_directory,
            validate_checkpoint,
            validate_service_binding,
        )
        from synthetic_api import CREATE

        nonlocal sealed_registry
        require(
            suite.lifecycle and instance.configuration["case_id"] == "LC",
            "checkpoint_owner",
        )
        require(len(checkpoint_records) < len(CHECKPOINT_IDS), "checkpoint_exhausted")
        checkpoint = CHECKPOINT_IDS[len(checkpoint_records)]
        row = None if checkpoint == "LC0" else lifecycle_command(checkpoint)
        stage = "LC1" if row is None else row.stage
        outputs = instance.evidence / "outputs"
        inputs = instance.evidence / "inputs"
        body = mapping(
            strict_json((outputs / "lifecycle" / (checkpoint + ".json")).read_bytes()),
            (
                "checkpoint_id",
                "input_binding",
                "starting_state",
                "ending_state",
                "service_before",
                "service_after",
                "commands",
                "previous_registry",
                "registry",
                "plans",
                "required_artifacts",
                "provider_ran",
            ),
        )
        require(body["checkpoint_id"] == checkpoint, "checkpoint_boundary_order")
        provider_ran = CHECKPOINT_IDS.index(checkpoint) >= CHECKPOINT_IDS.index(
            "LC1_validate"
        )
        require(body["provider_ran"] is provider_ran, "checkpoint_provider_scope")
        previous_registry = mapping(body["previous_registry"])
        current_registry = verify_registry(inputs, body["registry"], "LC")
        registry_extends(previous_registry, current_registry)
        require(
            sealed_registry is None or previous_registry == sealed_registry,
            "checkpoint_registry_chain",
        )
        binding = mapping(body["input_binding"])
        require(
            binding["registry_sha256"] == sha256(encode(previous_registry)),
            "checkpoint_input_generation",
        )
        require(
            strict_json(
                (
                    inputs / "checkpoints" / checkpoint / "input-binding.json"
                ).read_bytes()
            )
            == binding,
            "checkpoint_input_original",
        )
        allow_empty = CHECKPOINT_IDS.index(checkpoint) < CHECKPOINT_IDS.index(
            "LC1_apply"
        )
        require(
            state_binding(outputs / "work/terraform.tfstate", allow_empty=allow_empty)
            == body["ending_state"],
            "checkpoint_state_original",
        )
        predecessor = (
            None
            if not checkpoint_records
            else CHECKPOINT_IDS[len(checkpoint_records) - 1]
        )
        if predecessor is not None:
            prior = checkpoint_records[predecessor]
            require(
                body["starting_state"] == prior["ending_state"]
                and body["service_before"] == prior["service_after"],
                "checkpoint_continuity",
            )
            require(
                sha256(
                    (
                        evidence / "checkpoints" / predecessor / "manifest.json"
                    ).read_bytes()
                )
                == checkpoint_hashes[predecessor],
                "checkpoint_predecessor_changed",
            )
        service = validate_service_binding(body["service_after"])
        for revision in range(1, integer(service["revision"]) + 1):
            canonical = mapping(
                strict_json((inputs / f"effect-{revision}.json").read_bytes())
            )
            canaries = mapping(
                strict_json((inputs / "synthetic-inputs.json").read_bytes())
            )
            expected_state = dict(CREATE)
            expected_state.update(
                {
                    "client_id": "gmi-synthetic-client",
                    "client_secret": canaries[
                        "initial_secret"
                        if revision < 3
                        else "login_v1"
                        if revision == 3
                        else "login_v2"
                    ],
                    "token_endpoint_auth_method": "client_secret_post"
                    if revision == 1
                    else "client_secret_basic",
                }
            )
            require(
                encode(canonical) == encode(expected_state),
                "checkpoint_canonical_effect",
            )
            if revision == service["revision"]:
                require(
                    sha256(encode(canonical)) == service["state_sha256"],
                    "checkpoint_canonical_hash",
                )
        windows: list[JSON] = []
        prefixes: list[Record] = []
        for producer in PRODUCERS:
            raw = (outputs / "journals" / (producer + ".jsonl")).read_bytes()
            events = reconcile_journal(raw, suite, prefix=True)
            require(
                all(
                    event["producer_id"] == producer
                    and event["run_id"] == run_id
                    and event["case_id"] == "LC"
                    for event in events
                ),
                "checkpoint_journal_identity",
            )
            require(
                len(raw.splitlines()) == len(events), "checkpoint_duplicate_original"
            )
            prefixes.extend(events)
            windows.append(
                {
                    "producer_id": producer,
                    "producer_epoch": events[0]["producer_epoch"],
                    "first_seq": 1,
                    "final_seq": len(events),
                    "produced": len(events),
                    "delivered": len(events),
                    "lost": 0,
                    "original_sha256": sha256(raw),
                    "original_bytes": len(raw),
                }
            )
        require(
            {sha256(encode(event)) for event in prefixes}
            == {sha256(encode(event)) for event in delivered},
            "checkpoint_delivery_loss",
        )
        command_events = [
            event
            for event in prefixes
            if event["checkpoint_id"] == (None if row is None else checkpoint)
        ]
        values = counters(provider_ran)
        for field, kind in {
            "received": "ingress_start",
            "admitted": "request_admitted",
            "completed": "request_completed",
            "effects": "effect_committed",
            "tls_connections": "connection_accepted",
            "reconciliations": "reservation_used",
            "additional_received": "ingress_rejected",
        }.items():
            values[field] = sum(event["kind"] == kind for event in command_events)
        values["tls_failures"] = sum(
            event["kind"] == "tls_end" and event["result"] == "failure"
            for event in command_events
        )
        expected_window = LIFECYCLE_WINDOWS.get(checkpoint, ())
        require(
            all(
                values[field] == len(expected_window)
                for field in ("received", "admitted", "completed")
            ),
            "checkpoint_receipts",
        )
        require(
            values["effects"]
            == sum(
                step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                for step in expected_window
            ),
            "checkpoint_effects",
        )
        require(
            all(
                values[field] == 0
                for field in (
                    "tls_failures",
                    "additional_received",
                    "reconciliations",
                    "token_posts_received",
                    "redirects_emitted",
                )
            ),
            "checkpoint_forbidden_traffic",
        )
        if row is not None:
            lifetime = mapping(
                strict_json(
                    (
                        inputs
                        / "checkpoints"
                        / checkpoint
                        / (row.command + "-ipc-lifetime.json")
                    ).read_bytes()
                )
            )
            require(
                lifetime["all_tracees_reaped"] is True
                and integer(lifetime["plugin_connections"]) <= 8
                and integer(lifetime["peak_plugin_sockets"]) <= 4,
                "checkpoint_command_reap",
            )
            from isolation import verify_checkpoint_completion

            verify_checkpoint_completion(command_events, lifetime)
            process = mapping(
                strict_json(
                    (
                        inputs
                        / "checkpoints"
                        / checkpoint
                        / (row.command + "-process.json")
                    ).read_bytes()
                )
            )
            root_exits = [
                mapping(item)
                for item in sequence(lifetime["exits"])
                if mapping(item)["process_ref"]
                == "process-" + str(integer(process["pid"], 1))
            ]
            require(
                len(root_exits) == 1
                and root_exits[0]["exit"] == row.expected_exit
                and root_exits[0]["signal"] is None,
                "checkpoint_actual_engine_exit",
            )
        require(source_inventory(source, suite) == hashes, "checkpoint_source_changed")
        root = evidence / "checkpoints"
        if not root.exists():
            root.mkdir(mode=0o700)
        destination = root / checkpoint
        destination.mkdir(mode=0o700)
        if sealed_registry is None:
            write_private(root / "initial-registry.json", encode(previous_registry))
        write_private(destination / "input-registry.json", encode(current_registry))
        # Account every physical copy; hashes never deduplicate retained bytes.
        canary_values = {
            key: string(value)
            for key, value in mapping(
                strict_json((inputs / "synthetic-inputs.json").read_bytes())
            ).items()
        }
        scanner = Scanner(canary_values)
        scan_started = time.monotonic()
        artifacts, copied_bytes = copy_checkpoint_outputs(
            outputs,
            destination / "outputs",
            evidence,
            checkpoint,
            scanner,
            bundle,
            {string(item) for item in sequence(body["required_artifacts"])},
        )
        stage_scan_seconds[stage] = (
            stage_scan_seconds.get(stage, 0.0) + time.monotonic() - scan_started
        )
        stage_copy_bytes[stage] = stage_copy_bytes.get(stage, 0) + copied_bytes
        require(stage_scan_seconds[stage] <= 120, "checkpoint_cumulative_scan_deadline")
        live_bytes = sum(
            path.stat().st_size
            for path in outputs.rglob("*")
            if path.is_file() and not path.is_symlink()
        )
        require(
            stage_copy_bytes[stage] + live_bytes <= 134217728,
            "checkpoint_stage_retention_limit",
        )
        known_leaks.update(scanner.matches)
        manifest = validate_checkpoint(
            {
                "schema": CHECKPOINT_SCHEMA,
                "run_id": run_id,
                "evidence_profile": PROFILE,
                "case_id": "LC",
                "checkpoint_id": checkpoint,
                "predecessor_manifest_sha256": None
                if predecessor is None
                else checkpoint_hashes[predecessor],
                "source_hashes": hashes,
                "bundle_manifest_sha256": bundle_hash,
                "fixture_hashes": {name: hashes[name] for name in LIFECYCLE_FIXTURES},
                "input_binding": binding,
                "starting_state": body["starting_state"],
                "ending_state": body["ending_state"],
                "service_before": body["service_before"],
                "service_after": service,
                "commands": body["commands"],
                "artifacts": artifacts,
                "producer_windows": windows,
                "counts": values,
                "uncertainty": uncertainties(provider_ran),
                "validity": "valid",
                "omission": "fail" if scanner.matches else "pass",
                "sealed": True,
            }
        )
        raw_manifest = encode(manifest)
        write_private(destination / "manifest.json", raw_manifest)
        sync_directory(destination)
        sync_directory(root)
        require(
            (destination / "manifest.json").read_bytes() == raw_manifest
            and verify_registry(inputs, current_registry, "LC") == current_registry,
            "checkpoint_seal_readback",
        )
        manifest_hash = digest(sha256(raw_manifest))
        budget.seal_checkpoint(
            checkpoint, manifest_hash, values, sha256(encode(current_registry))
        )
        checkpoint_records[checkpoint] = manifest
        checkpoint_hashes[checkpoint] = manifest_hash
        sealed_registry = current_registry
        disposition = "blocked" if scanner.matches else "sealed"
        instance.send(
            {
                disposition: checkpoint,
                "manifest_sha256": manifest_hash,
                "registry_sha256": sha256(encode(current_registry)),
            }
        )

    suite_canaries: dict[str, str] = {}

    def final_lifecycle_scans() -> None:
        from artifact_scan import verify_registry, verify_snapshot_copy
        from contract import (
            CHECKPOINT_IDS,
            lifecycle_command,
            relative_path,
            validate_checkpoint,
        )

        require(suite.lifecycle and not owned, "canonical_scan_before_reap")
        case_names = (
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
        for name in case_names:
            values = mapping(
                strict_json(
                    (evidence / name / "inputs/synthetic-inputs.json").read_bytes()
                )
            )
            for channel, value in values.items():
                suite_canaries[name + "_" + channel] = string(value)
        all_artifacts.clear()
        physical_bytes = 0
        compatibility_bytes = 0
        lifecycle_original_seconds = 0.0
        for name in case_names:
            case_scan_started = time.monotonic()
            root = evidence / name
            result = mapping(strict_json((root / "result.json").read_bytes()))
            case = string(result["case_id"])
            registry = verify_registry(root / "inputs", result["input_registry"], case)
            scan_canaries = dict(suite_canaries)
            if case == "Q3":
                q3_values = mapping(
                    strict_json((root / "inputs/synthetic-inputs.json").read_bytes())
                )
                scan_canaries.update(
                    {key: string(q3_values[key]) for key in ("old", "new")}
                )
            scanner = Scanner(scan_canaries)
            records = scanner.inventory(
                root / "outputs",
                {string(item) for item in sequence(result["required_artifacts"])},
                bundle,
                unsafe_tmp=case == "Q3",
            )
            from artifact_scan import verify_input_inventory

            records.extend(
                verify_input_inventory(
                    root / "inputs",
                    {
                        string(mapping(item)["path"]): mapping(item)["sha256"]
                        for item in sequence(registry["entries"])
                    },
                )
            )
            for outer_artifact in sorted(root.iterdir()):
                if outer_artifact.name not in ("inputs", "outputs"):
                    require(
                        outer_artifact.is_file() and not outer_artifact.is_symlink(),
                        "canonical_outer_artifact_type",
                    )
                    records.append(scanner.artifact(outer_artifact))
            known_leaks.update(scanner.matches)
            retained = sum(
                integer(mapping(record)["bytes"])
                for record in records
                if mapping(record)["exists"]
            )
            physical_bytes += retained
            if case != "LC":
                compatibility_bytes += retained
            else:
                lifecycle_original_seconds = time.monotonic() - case_scan_started
            all_artifacts.extend(records)
        require(compatibility_bytes <= 536870912, "canonical_compatibility_retention")
        started = time.monotonic()
        stage_scanners: dict[str, Scanner] = {}
        root = evidence / "checkpoints"
        require(
            {path.name for path in root.iterdir()}
            == {*CHECKPOINT_IDS, "initial-registry.json"},
            "canonical_checkpoint_inventory",
        )
        previous_hash: JSON = None
        for checkpoint in CHECKPOINT_IDS:
            require(time.monotonic() - started <= 120, "canonical_lifecycle_deadline")
            stage = (
                "LC1" if checkpoint == "LC0" else lifecycle_command(checkpoint).stage
            )
            scanner = stage_scanners.setdefault(stage, Scanner(suite_canaries))
            folder = root / checkpoint
            raw = (folder / "manifest.json").read_bytes()
            record = validate_checkpoint(strict_json(raw))
            require(
                sha256(raw) == checkpoint_hashes[checkpoint]
                and record["predecessor_manifest_sha256"] == previous_hash
                and record == checkpoint_records[checkpoint],
                "canonical_checkpoint_chain",
            )
            previous_hash = sha256(raw)
            expected_files = {"manifest.json", "input-registry.json", "outputs"}
            for item in sequence(record["artifacts"]):
                artifact = mapping(item)
                if artifact["copy_path"] is None:
                    continue
                path = evidence / relative_path(artifact["copy_path"])
                expected_files.add(str(path.relative_to(folder)))
                if artifact["format"] == "directory":
                    require(
                        path.is_dir()
                        and not path.is_symlink()
                        and path.stat().st_mode & 0o777 == 0o700,
                        "canonical_snapshot_directory",
                    )
                    continue
                verify_snapshot_copy(path, artifact["copy_sha256"], artifact["bytes"])
                if artifact["format"] == "empty_shell":
                    require(path.stat().st_size == 0, "canonical_empty_shell")
                    copied_record = {
                        key: artifact[key]
                        for key in (
                            "logical_class",
                            "expected",
                            "exists",
                            "bytes",
                            "sha256",
                            "format",
                            "check",
                            "completeness",
                        )
                    }
                else:
                    copied_record = scanner.artifact(path)
                all_artifacts.append(copied_record)
                physical_bytes += integer(copied_record["bytes"])
            require(
                {str(path.relative_to(folder)) for path in folder.rglob("*")}
                == expected_files,
                "canonical_snapshot_extra_or_missing",
            )
            for name in ("manifest.json", "input-registry.json"):
                metadata = scanner.artifact(folder / name)
                all_artifacts.append(metadata)
                physical_bytes += integer(metadata["bytes"])
            known_leaks.update(scanner.matches)
        scanner = Scanner(suite_canaries)
        for path in (root / "initial-registry.json", evidence / "custody.json"):
            metadata = scanner.artifact(path)
            all_artifacts.append(metadata)
            physical_bytes += integer(metadata["bytes"])
        known_leaks.update(scanner.matches)
        require(
            time.monotonic() - started + lifecycle_original_seconds <= 120,
            "canonical_final_scan",
        )
        require(
            physical_bytes <= 1610612736 and time.monotonic() - suite_started <= 3000,
            "canonical_suite_limits",
        )
        if known_leaks:
            raise Failure("canonical_lifecycle_forbidden_persistence")

    def create_case(
        name: str,
        case_id: str,
        mode: str = "case",
        peer_port: int | None = None,
        fault: str | None = None,
    ) -> OwnedNamespace:
        """Start only a source-owned case after the suite reservation is durable."""
        case_root = evidence / name
        case_root.mkdir(mode=0o700)
        (case_root / "inputs").mkdir(mode=0o700)
        (case_root / "outputs").mkdir(mode=0o700)
        (case_root / "outputs/tmp").mkdir(mode=0o700)
        (case_root / "outputs/shm").mkdir(mode=0o700)
        write_private(case_root / "inputs/hosts", b"127.0.0.1 localhost\n")
        write_private(
            case_root / "inputs/resolv.conf", b"# No DNS service in this namespace.\n"
        )
        configuration: Record = {
            "case_id": case_id,
            "run_id": run_id,
            "mode": mode,
            "source_hashes": hashes,
            "peer_port": peer_port,
            "fault": fault,
            "command_id": None,
        }
        if suite.lifecycle:
            configuration.update(
                {"suite": SUITE, "evidence_profile": PROFILE, "checkpoint_id": None}
            )
        from contract import packet_suite

        packet_suite(configuration)
        instance = OwnedNamespace(
            bundle, source, case_root, configuration=configuration
        )
        owned.append(instance)
        instance.start()
        return instance

    def drive(
        instance: OwnedNamespace,
        *,
        pause_peer: bool = False,
        expected_fault: bool = False,
    ) -> Record:
        started = time.monotonic()
        stage_starts: dict[str, float] = {}
        active_command = cast(str | None, None)
        command_started = started
        readiness: dict[str, set[str]] = {}
        buffers = {instance.event_fd: b"", instance.fault_fd: b""}
        if instance.namespace_pid is None:
            buffers[instance.status_fd] = b""
        event_path = instance.evidence / "outer-events.jsonl"
        delivered: list[JSON] = (
            [strict_json(line) for line in event_path.read_bytes().splitlines()]
            if event_path.exists()
            else []
        )
        fault_seen = False
        timed_out = False
        paused = False
        lifetime: Record | None = None
        with (
            event_path.open("ab") as output,
            (instance.evidence / "outer-faults.jsonl").open("ab") as failures,
            selectors.DefaultSelector() as selector,
        ):

            def consume(fd: int, data: bytes, admit: bool) -> None:
                nonlocal active_command, command_started, fault_seen, paused
                buffers[fd] += data
                require(len(buffers[fd]) <= 1048576, "outer_pipe_limit")
                if fd == instance.status_fd:
                    if buffers[fd].endswith(b"}\n"):
                        instance.accept_status(buffers[fd])
                        buffers[fd] = b""
                        selector.unregister(fd)
                        instance.send(instance.configuration)
                    return
                while b"\n" in buffers[fd]:
                    line, buffers[fd] = buffers[fd].split(b"\n", 1)
                    if fd == instance.fault_fd:
                        fault = mapping(strict_json(line), ("fault",))
                        require(bool(string(fault["fault"])), "fault_code")
                        failures.write(line + b"\n")
                        failures.flush()
                        os.fsync(failures.fileno())
                        fault_seen = True
                        continue
                    event = validate_event(strict_json(line), suite)
                    output.write(line + b"\n")
                    output.flush()
                    os.fsync(output.fileno())
                    if not budget.observe(event):
                        continue
                    delivered.append(event)
                    kind = string(event["kind"])
                    case = string(instance.configuration["case_id"])
                    if (
                        suite.lifecycle
                        and case == "LC"
                        and kind == "artifact_checked"
                        and event["producer_id"] == "scanner"
                        and admit
                    ):
                        from contract import CHECKPOINT_IDS

                        if (
                            len(checkpoint_records) < len(CHECKPOINT_IDS)
                            and not known_leaks
                        ):
                            seal_lifecycle(instance, delivered)
                    command_value = event["command_id"]
                    if command_value is not None and admit:
                        command = string(command_value)
                        checkpoint = (
                            string(event["checkpoint_id"])
                            if suite.lifecycle and event["checkpoint_id"] is not None
                            else command
                        )
                        ready = readiness.setdefault(checkpoint, set())
                        if kind == "producer_ready":
                            ready.add(string(event["producer_id"]))
                        if kind == "capture_ready":
                            ready.add("capture")
                        needed = (
                            {"supervisor"}
                            if command in ("peer", "fault")
                            else {"server", "supervisor", "capture"}
                        )
                        if needed.issubset(ready) and "released" not in ready:
                            require(
                                instance.namespace_pid is not None,
                                "namespace_before_admission",
                            )
                            require(
                                source_inventory(source, suite) == hashes,
                                "source_changed_before_execution",
                            )
                            instance.census()
                            if command == "peer" and pause_peer:
                                paused = True
                                return
                            if command not in ("peer", "fault"):
                                budget.admit_command(case, checkpoint)
                            instance.send(
                                {"release": checkpoint if case == "LC" else command}
                            )
                            ready.add("released")
                            active_command = command
                            command_started = time.monotonic()
                        if kind == "process_end":
                            active_command = None
                        if (
                            suite.lifecycle
                            and case in ("Q0", "Q1", "Q2")
                            and kind == "capture_end"
                        ):
                            inputs = instance.evidence / "inputs"
                            trace = mapping(
                                strict_json(
                                    (
                                        inputs / (command + "-ipc-lifetime.json")
                                    ).read_bytes()
                                )
                            )
                            require(
                                trace["all_tracees_reaped"] is True,
                                "compatibility_command_reap",
                            )
                            exits = [
                                mapping(value) for value in sequence(trace["exits"])
                            ]
                            if case == "Q0":
                                require(len(exits) == 1, "probe_owned_exit")
                                root_exit = exits[0]
                            else:
                                process = mapping(
                                    strict_json(
                                        (
                                            inputs / (command + "-process.json")
                                        ).read_bytes()
                                    )
                                )
                                selected = [
                                    value
                                    for value in exits
                                    if value["process_ref"]
                                    == "process-" + str(integer(process["pid"], 1))
                                ]
                                require(len(selected) == 1, "compatibility_root_exit")
                                root_exit = selected[0]
                            budget.complete_command(
                                checkpoint,
                                {
                                    "command_id": checkpoint,
                                    "exit": root_exit["exit"],
                                    "signal": root_exit["signal"],
                                    "not_started": False,
                                },
                            )
                            active_command = None

            for fd in buffers:
                selector.register(fd, selectors.EVENT_READ)
            while instance.process.poll() is None or selector.get_map():
                instance.census()
                now = time.monotonic()
                limit = (
                    15
                    if active_command == "apply"
                    and instance.configuration["case_id"] == "Q2"
                    else (5 if active_command == "probe" else 120)
                )
                case_deadline = now - started > 300
                suite_deadline = now - suite_started > 900
                if suite.lifecycle and instance.configuration["case_id"] == "LC":
                    from contract import CHECKPOINT_IDS, lifecycle_command

                    index = min(len(checkpoint_records), len(CHECKPOINT_IDS) - 1)
                    stage = (
                        "LC1"
                        if index == 0
                        else lifecycle_command(CHECKPOINT_IDS[index]).stage
                    )
                    case_deadline = now - stage_starts.setdefault(stage, now) > 300
                    suite_deadline = now - suite_started > 3000
                if (
                    suite_deadline
                    or case_deadline
                    or (active_command is not None and now - command_started > limit)
                ):
                    timed_out = True
                    break
                ready_descriptors = selector.select(0.05)
                ready_descriptors.sort(
                    key=lambda item: item[0].fd != instance.status_fd
                )
                for key, _ in ready_descriptors:
                    fd = int(key.fd)
                    data = os.read(fd, 65536)
                    if not data:
                        selector.unregister(fd)
                        require(not buffers[fd], "partial_outer_pipe")
                        require(
                            fd != instance.status_fd
                            or instance.namespace_pid is not None,
                            "missing_namespace_status",
                        )
                        continue
                    consume(fd, data, not fault_seen)
                    if paused:
                        return {"paused": True}
                if fault_seen:
                    break
                for name in ("outer.stdout", "outer.stderr"):
                    require(
                        (instance.evidence / name).stat().st_size <= 8388608,
                        "outer_capture_limit",
                    )
            if fault_seen or timed_out:
                lifetime = instance.terminate()
                # Preserve and account every available tail through proved quiescence.
                drain_deadline = time.monotonic() + 5
                while selector.get_map():
                    require(time.monotonic() < drain_deadline, "outer_pipe_reap")
                    for key, _ in selector.select(0.05):
                        fd = int(key.fd)
                        data = os.read(fd, 65536)
                        if data:
                            consume(fd, data, False)
                        else:
                            selector.unregister(fd)
                            require(not buffers[fd], "partial_shutdown_capture")
            else:
                lifetime = instance.finish()
        assert lifetime is not None

        instance.close_pipes()
        owned.remove(instance)
        lifetime_records.append(lifetime)
        write_private(instance.evidence / "outer-lifetime.json", encode(lifetime))
        require(not timed_out, "native_deadline")
        require(fault_seen == expected_fault, "unexpected_fault_disposition")
        result = mapping(strict_json((instance.evidence / "result.json").read_bytes()))
        result["outer_lifetime"] = lifetime
        result["outer_fault_seen"] = fault_seen
        identity = mapping(result["isolation"])
        namespace_ids = mapping(identity["namespaces"])
        require(
            all(
                namespace_ids[name] != os.readlink("/proc/self/ns/" + name)
                for name in ("user", "mnt", "pid", "net", "ipc", "uts")
            ),
            "shared_host_namespace",
        )
        raw_journals = instance.evidence / "outputs/journals"
        invalid_journals = 0
        journal_events: list[JSON] = []
        ledgers: list[JSON] = []
        for name in ("server", "supervisor", "capture", "scanner"):
            raw = (raw_journals / (name + ".jsonl")).read_bytes()
            try:
                events = reconcile_journal(raw, suite)
                journal_events.extend(events)
                ledgers.append(
                    {
                        "producer": name,
                        "epoch": events[0]["producer_epoch"],
                        "coverage_ids": mapping(events[0]["safe_detail"])[
                            "coverage_ids"
                        ],
                        "ready_seq": events[0]["seq"],
                        "final_seq": events[-1]["seq"],
                        "produced": mapping(events[-1]["safe_detail"])["produced"],
                        "delivered": mapping(events[-1]["safe_detail"])["delivered"],
                        "lost": 0,
                        "seal_sha256": sha256(raw),
                        "completeness": "complete",
                    }
                )
            except Invalid:
                invalid_journals += 1
                ledgers.append(
                    {
                        "producer": name,
                        "epoch": None,
                        "coverage_ids": [],
                        "ready_seq": None,
                        "final_seq": None,
                        "produced": None,
                        "delivered": None,
                        "lost": None,
                        "seal_sha256": sha256(raw),
                        "completeness": "incomplete",
                    }
                )
        result["ledger_metadata"] = {
            "producers": ledgers,
            "outer_reconciled": not expected_fault,
            "injected_child_invalid": expected_fault,
        }
        if expected_fault:
            require(
                invalid_journals > 0 and result.get("exit") == 2,
                "fault_detector_did_not_reject",
            )
            exits = sequence(lifetime["descendant_exits"])
            require(
                any(mapping(item)["signal"] == 9 for item in exits),
                "stubborn_descendant_sigkill_required",
            )
        else:
            require(invalid_journals == 0, "native_journal_incomplete")
            # Delivery duplicates may be deduplicated, but a record cannot disappear.
            require(
                {sha256(encode(value)) for value in journal_events}
                == {sha256(encode(value)) for value in delivered},
                "outer_delivery_loss",
            )
            require(
                result.get("exit") in (0, 1)
                and lifetime["bwrap_exit"] == result.get("exit"),
                "native_case_failed",
            )
            observed = {
                "received": "ingress_start",
                "admitted": "request_admitted",
                "completed": "request_completed",
                "effects": "effect_committed",
                "tls_connections": "connection_accepted",
                "reconciliations": "reservation_used",
            }
            values = mapping(result["counts"])
            for field_name, event_kind in observed.items():
                require(
                    values[field_name]
                    == sum(mapping(e)["kind"] == event_kind for e in journal_events),
                    "server_counter_reconciliation",
                )
            require(
                values["tls_failures"]
                == sum(
                    mapping(e)["kind"] == "tls_end"
                    and mapping(e)["result"] == "failure"
                    for e in journal_events
                ),
                "tls_counter_reconciliation",
            )
            require(
                values["additional_received"]
                == sum(
                    mapping(event)["kind"] == "ingress_rejected"
                    for event in journal_events
                ),
                "additional_counter_reconciliation",
            )
        if expected_fault:
            expected_code = "injected_" + string(instance.configuration["fault"])
            fault_records = [
                mapping(strict_json(line))
                for line in (instance.evidence / "outer-faults.jsonl")
                .read_bytes()
                .splitlines()
            ]
            require(
                fault_records == [{"fault": expected_code}]
                and instance.configuration["case_id"] == "Q4"
                and instance.configuration["mode"] == "fault"
                and result["provider_ran"] is False
                and all(value == 0 for value in mapping(result["counts"]).values())
                and not any(
                    mapping(event)["kind"]
                    in (
                        "ingress_start",
                        "effect_committed",
                        "connection_accepted",
                        "ipc_open",
                    )
                    for event in delivered
                ),
                "expected_fault_scope_not_proven",
            )
        else:
            fields = {
                "received": "ingress_start",
                "tls_connections": "connection_accepted",
                "effects": "effect_committed",
                "reconciliations": "reservation_used",
                "additional_received": "ingress_rejected",
                "plugin_connections": "ipc_open",
            }
            for field, event_kind in fields.items():
                reconciled_counts[field] = integer(reconciled_counts[field]) + sum(
                    mapping(event)["kind"] == event_kind for event in journal_events
                )
            reconciled_counts["tls_failures"] = integer(
                reconciled_counts["tls_failures"]
            ) + sum(
                mapping(event)["kind"] == "tls_end"
                and mapping(event)["result"] == "failure"
                for event in journal_events
            )
        canaries = {
            key: string(value)
            for key, value in mapping(
                strict_json(
                    (instance.evidence / "inputs/synthetic-inputs.json").read_bytes()
                )
            ).items()
        }
        scanner = Scanner(canaries)
        final_artifacts = scanner.inventory(
            instance.evidence / "outputs",
            {string(value) for value in sequence(result["required_artifacts"])},
            bundle,
            unsafe_tmp=instance.configuration["case_id"] == "Q3",
        )
        from artifact_scan import verify_input_inventory

        final_artifacts.extend(
            verify_input_inventory(
                instance.evidence / "inputs", mapping(result["declared_inputs"])
            )
        )
        if expected_fault:
            require(
                (instance.evidence / "outputs/tmp/abnormal-exit.txt").read_bytes()
                == b"retained after injected exit\n",
                "tmp_after_namespace_exit",
            )
        for artifact in sorted(instance.evidence.iterdir()):
            if artifact.name not in ("inputs", "outputs"):
                require(
                    artifact.is_file() and not artifact.is_symlink(),
                    "outer_artifact_type",
                )
                final_artifacts.append(scanner.artifact(artifact))
        require(
            sum(
                integer(mapping(item)["bytes"]) if mapping(item)["exists"] else 0
                for item in all_artifacts + final_artifacts
            )
            <= 536870912,
            "suite_artifact_limit",
        )
        all_artifacts.extend(final_artifacts)
        result["artifacts"] = final_artifacts
        known_leaks.update(scanner.matches)
        if scanner.matches or (result.get("exit") == 1 and not expected_fault):
            raise Failure("forbidden_persistence_or_semantic_failure")
        return result

    try:
        # Guard rejection happens before any namespace/provider launch.
        for arguments in (
            [
                "--suite",
                "fresh-basic",
                "--bundle-root",
                str(bundle),
                "--evidence-root",
                str(evidence / "guard-unused"),
            ],
            ["--suite", SUITE, "--suite", SUITE, "--evidence-root", str(evidence)],
        ):
            try:
                parse_cli(arguments)
            except Invalid:
                pass
            else:
                raise Invalid("guard_control_failed")
        peer = create_case("Q0-peer", "Q0", mode="peer")
        drive(peer, pause_peer=True)
        peer_value = mapping(
            strict_json((peer.evidence / "inputs/peer.json").read_bytes())
        )
        q0 = create_case("Q0", "Q0", peer_port=integer(peer_value["port"], 1))
        results["Q0"] = drive(q0)
        peer.send({"release": "peer"})
        drive(peer)
        results["Q3"] = drive(create_case("Q3", "Q3"))
        faults: list[JSON] = []
        for fault_name in (
            "server_sequence",
            "capture_loss",
            "lifetime_overflow",
            "stubborn",
        ):
            faults.append(
                drive(
                    create_case(
                        "Q4-" + fault_name, "Q4", mode="fault", fault=fault_name
                    ),
                    expected_fault=True,
                )
            )
        results["Q4"] = mapping(faults[-1])
        results["Q4"]["fault_controls"] = faults
        results["Q4"]["actual_exit"] = [
            {
                "command_id": "injected-" + str(index),
                "exit": mapping(item)["exit"],
                "signal": None,
                "not_started": False,
            }
            for index, item in enumerate(faults)
        ]
        results["Q4"]["expected_exit"] = list(sequence(results["Q4"]["actual_exit"]))
        results["Q4"]["findings"] = ["injected_children_invalid_blocked_exit_2"]
        require(
            integer(aggregate["effects"]) + 3 <= task_effect_ceiling,
            "q1_effect_budget_unavailable",
        )
        # Qualify the negative trust path before spending Q1's mutation allowance.
        results["Q2"] = drive(create_case("Q2", "Q2"))
        results["Q1"] = drive(create_case("Q1", "Q1"))
        if suite.lifecycle:
            from contract import CHECKPOINT_IDS

            require(time.monotonic() - suite_started <= 900, "compatibility_deadline")
            results["LC"] = drive(create_case("LC", "LC"))
            require(
                list(checkpoint_records) == list(CHECKPOINT_IDS),
                "missing_lifecycle_checkpoint",
            )
            final_lifecycle_scans()
        require(source_inventory(source, suite) == hashes, "executed_source_changed")
        cases: list[JSON] = []
        totals = counters(True)
        for name in CASE_IDS:
            result = results[name]
            provider_ran = result["provider_ran"] is True
            values = mapping(result["counts"], COUNTERS)
            for key in COUNTERS:
                if key not in ("attempted", "retries", "redirects"):
                    totals[key] = integer(totals[key]) + integer(values[key])
            cases.append(
                {
                    "id": name,
                    "validity": "valid",
                    "omission": "pass" if name in ("Q1", "Q2", "LC") else "blocked",
                    "control_result": "not_applicable"
                    if name in ("Q1", "LC")
                    else "pass",
                    "expected_exit": result["expected_exit"],
                    "actual_exit": result["actual_exit"],
                    "request_counts": values,
                    "uncertainty": uncertainties(provider_ran),
                    "artifact_completeness": "complete",
                    "safe_findings": result["findings"],
                    "observation": {
                        "client_gate": "not_claimed",
                        "client_status": "not_observed_by_design"
                        if provider_ran
                        else "no_provider_proven",
                        "server_gate": "pass",
                        "lifetime_gate": "pass",
                        "coverage_ids": [
                            cast(JSON, kind)
                            for kind in sorted(
                                {
                                    kind
                                    for coverage in PRODUCER_COVERAGE.values()
                                    for kind in coverage
                                }
                            )
                        ],
                        "ledger_metadata": result["ledger_metadata"],
                        "client_stage_counts": client_stages(provider_ran),
                        "source_expectations": {
                            "q1_received": 6,
                            "q1_effects": 3,
                            "label": "source_derived",
                        },
                    },
                }
            )
        summary: Record = {
            "schema": SUMMARY_SCHEMA,
            "evidence_profile": PROFILE,
            "suite": SUITE,
            "source_commit": BASELINE,
            "versions": {
                "terraform": "1.15.9",
                "provider": "1.56.0",
                "python": "3.13.15",
                "cryptography": "50.0.1",
                "bubblewrap": "0.11.0",
            },
            "safe_platform": "linux_amd64",
            "cases": cases,
            "totals": {
                "request_counts": totals,
                "client_stage_counts": {key: None for key in CLIENT_STAGES},
                "uncertainty": uncertainties(True, "aggregate"),
            },
            "artifact_metadata": all_artifacts,
            "residual_gates": list(RESIDUAL_GATES),
        }
        if suite.lifecycle:
            from contract import LIFECYCLE_STAGES

            stages: list[JSON] = []
            for stage in LIFECYCLE_STAGES:
                stage_case = mapping(strict_json(encode(cases[-1])))
                stage_case["id"] = stage
                stage_records = [
                    record
                    for checkpoint, record in checkpoint_records.items()
                    if checkpoint.startswith(stage + "_")
                ]
                stage_values = counters(True)
                for key in COUNTERS:
                    if key not in ("attempted", "retries", "redirects"):
                        stage_values[key] = sum(
                            integer(mapping(record["counts"])[key])
                            for record in stage_records
                        )
                stage_case["request_counts"] = stage_values
                for field, key in (
                    ("expected_exit", "expected"),
                    ("actual_exit", "actual"),
                ):
                    stage_case[field] = [
                        mapping(sequence(record["commands"])[0])[key]
                        for record in stage_records
                    ]
                stage_case["safe_findings"] = [
                    "same_marker_no_planned_secret_update"
                    if stage == "LC3"
                    else "lifecycle_stage_complete"
                ]
                stages.append(stage_case)
            summary["lifecycle_checkpoints"] = stages
            summary["grant_status"] = budget.status_projection()
        validate_summary(summary, suite)
        endpoint_case = "LC" if suite.lifecycle else "Q1"
        endpoint = strict_json(
            (evidence / endpoint_case / "inputs/endpoint.json").read_bytes()
        )
        run: Record = {
            "schema": RUN_SCHEMA,
            "evidence_profile": PROFILE,
            "suite": SUITE,
            "source_commit": BASELINE,
            "source_file_hashes": hashes,
            "bundle_manifest_hash": bundle_hash,
            "case_ids": list(CASE_IDS),
            "isolation_check_results": [
                results[name]["isolation"] for name in CASE_IDS
            ],
            "endpoint": endpoint,
            "artifact_expectations": {
                name: results[name]["required_artifacts"] for name in CASE_IDS
            },
            "budgets": BUDGETS,
        }
        if suite.lifecycle:
            from contract import CHECKPOINT_IDS, LIFECYCLE_CONTRACT, suite_budgets

            run.update(
                {
                    "grant_binding": {
                        "grant": suite.grant,
                        "baseline": BASELINE,
                        "contract_blob": LIFECYCLE_CONTRACT,
                        "source_hashes": hashes,
                        "bundle_manifest_hash": bundle_hash,
                    },
                    "checkpoint_ids": list(CHECKPOINT_IDS),
                    "checkpoint_manifests": checkpoint_hashes,
                    "budgets": suite_budgets(suite),
                }
            )
        validate_run(run, suite)
        write_private(evidence / "run.json", encode(run))
        write_private(evidence / "summary.json", encode(summary))
        if suite.lifecycle:
            scanner = Scanner(suite_canaries)
            terminal_bytes = 0
            for name in ("run.json", "summary.json"):
                terminal_bytes += integer(scanner.artifact(evidence / name)["bytes"])
            if scanner.matches:
                raise Failure("terminal_record_canary_persistence")
            require(
                terminal_bytes
                + sum(
                    integer(mapping(item)["bytes"])
                    for item in all_artifacts
                    if mapping(item)["exists"]
                )
                <= 1610612736
                and time.monotonic() - suite_started <= 3000,
                "terminal_record_limits",
            )
        require(not owned, "budget_before_complete_reap")
        budget.complete(reconciled_counts)
        print(encode(summary).decode("ascii"), end="")
        return 0
    except (
        Failure,
        Invalid,
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        TypeError,
    ) as exc:
        failure = exc
        if owned and isinstance(failure, Failure):
            failure = Invalid("failure_before_complete_native_reconciliation")
        # Termination proves quiescence, never the absence of an undelivered effect.
        try:
            budget.quarantine()
        except (OSError, Invalid):
            failure = Invalid("budget_quarantine_incomplete")
        for instance in list(owned):
            try:
                lifetime_records.append(instance.terminate())
                instance.close_pipes()
            except (Invalid, OSError):
                lifetime_records.append(
                    {"all_owned_dead": None, "reap_complete": False}
                )
                failure = Invalid("termination_evidence_incomplete")
            owned.remove(instance)
        failure_record: Record = {
            "validity": "valid" if isinstance(failure, Failure) else "invalid",
            "omission": "fail" if isinstance(failure, Failure) else "blocked",
            "exit": 1 if isinstance(failure, Failure) else 2,
            "safe_code": str(failure)
            if isinstance(failure, (Invalid, Failure))
            else "required_evidence_invalid",
            "completed_cases": [cast(JSON, name) for name in sorted(results)],
            "owned_lifetimes": lifetime_records,
            "profile": PROFILE,
            "source_commit": BASELINE,
        }
        if suite.lifecycle:
            from contract import CHECKPOINT_IDS

            current = budget.current
            admissions = (
                [] if current is None else sequence(current["checkpoint_admissions"])
            )
            started = {mapping(item)["checkpoint_id"] for item in admissions}
            failure_record.update(
                {
                    "known_leak_channels": [
                        cast(JSON, name) for name in sorted(known_leaks)
                    ],
                    "checkpoint_manifests": checkpoint_hashes,
                    "command_admissions": admissions,
                    "remaining_lifecycle_commands": [
                        {
                            "command_id": name,
                            "exit": None,
                            "signal": None,
                            "not_started": True,
                        }
                        for name in CHECKPOINT_IDS[1:]
                        if name not in started
                    ],
                    "grant_status": None
                    if current is None
                    else budget.status_projection(),
                }
            )
        write_private(evidence / "failure.json", encode(failure_record))
        print(
            "P0-BB Failed: valid omission/semantic failure."
            if isinstance(failure, Failure)
            else "P0-BB Invalid: required native gate did not pass."
        )
        return 1 if isinstance(failure, Failure) else 2
    finally:
        budget.close()


if __name__ == "__main__":
    try:
        _load_fixed_sources()
    except (OSError, ValueError, RuntimeError, ImportError):
        print("P0-BB Invalid: fixed source admission rejected.")
        sys.exit(2)
    from contract import Invalid

    try:
        sys.exit(main())
    except (Invalid, OSError, ValueError, RuntimeError, TypeError, KeyError):
        print("P0-BB Invalid: admission rejected.")
        sys.exit(2)
