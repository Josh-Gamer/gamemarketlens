"""The sole public CLI for bounded P0-BB execution and evidence custody."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path


def _load_fixed_sources() -> None:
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
        BASELINE,
        BUDGETS,
        CASE_IDS,
        CLIENT_STAGES,
        COUNTERS,
        JSON,
        PROFILE,
        RESIDUAL_GATES,
        RUN_SCHEMA,
        SUITE,
        SUMMARY_SCHEMA,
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
    bundle, evidence = parse_cli(sys.argv[1:])
    require(
        not evidence.is_relative_to(source.parents[1])
        and not source.is_relative_to(evidence),
        "repository_evidence_overlap",
    )
    _, bundle_hash = validate_bundle(bundle)
    hashes = source_inventory(source)
    require(
        hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest()
        == "93a93f4c8af5ae6f127fb0310f923d5fab89eb7257a0b801eec2e44b3f199840",
        "qualified_interpreter",
    )
    os.umask(0o077)
    # The OS account owns one fixed grant, independent of bundle/evidence roots.
    from contract import BudgetLedger, correction_ledger_path

    budget = BudgetLedger(correction_ledger_path())
    aggregate = budget.counts
    task_effect_ceiling = 3
    reconciled_counts: Record = {name: 0 for name in aggregate}
    run_id = "run-" + os.urandom(12).hex()
    try:
        budget.reserve(run_id, evidence, hashes)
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
    owned: list[OwnedNamespace] = []

    def create_case(
        name: str,
        case_id: str,
        mode: str = "case",
        peer_port: int | None = None,
        fault: str | None = None,
    ) -> OwnedNamespace:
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
        instance = OwnedNamespace(bundle, source, case_root, configuration)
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
        active_command: str | None = None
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
                    event = validate_event(strict_json(line))
                    output.write(line + b"\n")
                    output.flush()
                    os.fsync(output.fileno())
                    if not budget.observe(event):
                        continue
                    delivered.append(event)
                    kind = string(event["kind"])
                    command_value = event["command_id"]
                    if command_value is not None and admit:
                        command = string(command_value)
                        ready = readiness.setdefault(command, set())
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
                                source_inventory(source) == hashes,
                                "source_changed_before_execution",
                            )
                            instance.census()
                            if command == "peer" and pause_peer:
                                paused = True
                                return
                            instance.send({"release": command})
                            ready.add("released")
                            active_command = command
                            command_started = time.monotonic()
                        if kind == "process_end":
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
                if (
                    now - suite_started > 900
                    or now - started > 300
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
                events = reconcile_journal(raw)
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
        require(source_inventory(source) == hashes, "executed_source_changed")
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
                    "omission": "pass" if name in ("Q1", "Q2") else "blocked",
                    "control_result": "not_applicable" if name == "Q1" else "pass",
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
        validate_summary(summary)
        endpoint = strict_json((evidence / "Q1/inputs/endpoint.json").read_bytes())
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
        validate_run(run)
        write_private(evidence / "run.json", encode(run))
        write_private(evidence / "summary.json", encode(summary))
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
        write_private(
            evidence / "failure.json",
            encode(
                {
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
            ),
        )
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
