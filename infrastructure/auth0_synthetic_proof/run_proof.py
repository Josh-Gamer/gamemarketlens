"""The sole public CLI for bounded P0-BB execution and evidence custody."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import contract


def c5_case_result(
    case: str,
    result: contract.Record | None,
    checkpoints: dict[str, contract.Record],
    admissions: list[contract.JSON],
    *,
    namespace_started: bool,
    verified: bool,
) -> contract.Record:
    """Project source-owned stage evidence, preserving incomplete and unstarted work."""
    from contract import (
        C5_BASE_RESULT_KEYS,
        C5_CASES,
        C5_COMMANDS,
        C5_STAGES,
        C5_VARIANTS,
        C5_WINDOWS,
        CLIENT_COUNTERS,
        COMMAND_IDS,
        COUNTERS,
        JSON,
        Record,
        c5_count_evidence,
        c5_expected_exit,
        choice,
        client_stages,
        counters,
        encode,
        integer,
        mapping,
        require,
        sequence,
        validate_c5_result,
        validate_exit,
    )

    choice(case, C5_CASES)
    source_rows = tuple(row for row in C5_COMMANDS if row.case_id == case)
    admitted = {
        mapping(item)["checkpoint_id"]: mapping(item)
        for item in admissions
        if mapping(item)["case_id"] == case
    }
    reported = (
        {}
        if result is None
        else {
            mapping(item)["command_id"]: mapping(item)
            for item in sequence(result["actual_exit"])
        }
    )
    outcomes: dict[str, Record] = {}
    for row in source_rows:
        if row.checkpoint in reported:
            outcome = reported[row.checkpoint]
        elif row.checkpoint in admitted:
            outcome = mapping(admitted[row.checkpoint]["actual_exit"])
        else:
            outcome = c5_expected_exit(row, not_started=True)
        validate_exit(outcome)
        require(
            outcome["command_id"] == row.checkpoint
            and (row.checkpoint in admitted) == (outcome["not_started"] is False),
            "c5_result_admission_identity",
        )
        outcomes[row.checkpoint] = outcome

    def observation(provider_ran: bool, http: int, effects: int) -> Record | None:
        if not verified or result is None:
            return None
        ledgers = mapping(result["ledger_metadata"])
        coverage: list[JSON] = [
            item
            for item in sorted(
                {
                    item
                    for raw in sequence(ledgers["producers"])
                    for item in sequence(mapping(raw)["coverage_ids"])
                    if isinstance(item, str)
                }
            )
        ]
        return {
            "client_gate": "not_claimed",
            "client_status": "not_observed_by_design"
            if provider_ran
            else "no_provider_proven",
            "server_gate": "pass",
            "lifetime_gate": "pass",
            "coverage_ids": coverage,
            "ledger_metadata": ledgers,
            "client_stage_counts": client_stages(provider_ran),
            "source_expectations": {
                "label": "source_derived",
                "http": http,
                "effects": effects,
            },
        }

    stages: list[JSON] = []
    responses: list[JSON] = []
    for stage in C5_STAGES:
        rows = tuple(row for row in source_rows if row.stage == stage)
        identity = case + "_" + stage
        expected_ids = ((case + "0",) if stage == "B" else ()) + tuple(
            row.checkpoint for row in rows
        )
        available = [name for name in expected_ids if name in checkpoints]
        actual: list[JSON] = [outcomes[row.checkpoint] for row in rows]
        started = (
            bool(available)
            or any(mapping(item)["not_started"] is False for item in actual)
            or (stage == "B" and namespace_started)
        )
        provider_ran = any(
            outcomes[row.checkpoint]["not_started"] is False
            and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
            for row in rows
        )
        records = [checkpoints[name] for name in available]
        evidence_complete = verified and all(
            outcomes[row.checkpoint]["not_started"] is True
            or (
                row.checkpoint in checkpoints
                and checkpoints[row.checkpoint]["validity"] == "valid"
                and checkpoints[row.checkpoint]["sealed"] is True
            )
            for row in rows
        )
        passed = (
            started
            and evidence_complete
            and available == list(expected_ids)
            and all(
                record["omission"] == record["operation_result"] == "pass"
                for record in records
            )
            and encode(actual) == encode([c5_expected_exit(row) for row in rows])
        )
        values = counters(provider_ran)
        for field in COUNTERS:
            if field not in CLIENT_COUNTERS:
                children = [mapping(record["counts"])[field] for record in records]
                values[field] = (
                    0
                    if not started
                    else None
                    if not evidence_complete or any(item is None for item in children)
                    else sum(integer(item) for item in children)
                )
        state = "complete" if passed else "stopped" if started else "not_started"
        validity = "valid" if started and evidence_complete else "invalid"
        omission = (
            "pass"
            if passed
            else "fail"
            if evidence_complete
            and any(record["omission"] == "fail" for record in records)
            else "blocked"
        )
        observed = (
            observation(
                provider_ran,
                sum(len(C5_WINDOWS.get(row.checkpoint, ())) for row in rows),
                sum(
                    step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                    for row in rows
                    for step in C5_WINDOWS.get(row.checkpoint, ())
                ),
            )
            if started
            else None
        )
        _, uncertainty = c5_count_evidence(values, provider_ran, validity, identity)
        if started and observed is None:
            uncertainty.append(
                {
                    "field": "observation",
                    "scope": identity,
                    "reason": "required_evidence_unavailable",
                }
            )
        value: Record = {
            "id": identity,
            "stage_id": stage,
            "validity": validity,
            "omission": omission,
            "operation_result": "pass"
            if passed
            else "fail"
            if evidence_complete and started
            else "blocked",
            "completion_state": state,
            "artifact_completeness": "complete"
            if evidence_complete and started
            else "incomplete"
            if started
            else "not_started",
            "control_result": (
                "pass"
                if passed
                else "fail"
                if evidence_complete and started
                else "blocked"
            )
            if case == "C5C"
            else "not_applicable",
            "expected_exit": [c5_expected_exit(row) for row in rows],
            "actual_exit": actual,
            "request_counts": values,
            "uncertainty": uncertainty,
            "safe_findings": [
                "c5_complete"
                if passed
                else "c5_not_started"
                if not started
                else "c5_evidence_incomplete"
                if not evidence_complete
                else "c5_normal_output_match"
                if omission == "fail"
                else "c5_operation_mismatch"
            ],
            "observation": observed,
            "checkpoint_ids": [name for name in available],
        }
        validate_c5_result(value, case, stage)
        stages.append(value)
        for record in records:
            responses.extend(sequence(record["response_observations"]))
    started_case = namespace_started or bool(admitted)
    complete_case = all(
        mapping(stage)["completion_state"] == "complete" for stage in stages
    )
    complete_evidence = verified and all(
        mapping(stage)["artifact_completeness"] in ("complete", "not_started")
        for stage in stages
    )
    provider_ran = any(
        outcomes[row.checkpoint]["not_started"] is False
        and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in source_rows
    )
    counts = counters(provider_ran)
    for field in COUNTERS:
        if field not in CLIENT_COUNTERS:
            children = [
                mapping(mapping(stage)["request_counts"])[field] for stage in stages
            ]
            counts[field] = (
                None
                if any(item is None for item in children)
                else sum(integer(item) for item in children)
            )
    validity = "valid" if started_case and complete_evidence else "invalid"
    observed = observation(provider_ran, 15, 4) if started_case else None
    _, uncertainty = c5_count_evidence(counts, provider_ran, validity, case)
    if started_case and observed is None:
        uncertainty.append(
            {
                "field": "observation",
                "scope": case,
                "reason": "required_evidence_unavailable",
            }
        )
    selected = next(
        (
            mapping(stage)
            for stage in stages
            if mapping(stage)["completion_state"] != "complete"
        ),
        mapping(stages[-1]),
    )
    value = {key: selected[key] for key in C5_BASE_RESULT_KEYS}
    value.update(
        {
            "id": case,
            "variant": C5_VARIANTS[case],
            "validity": validity,
            "operation_result": "pass"
            if complete_case
            else "fail"
            if complete_evidence and started_case
            else "blocked",
            "completion_state": "complete"
            if complete_case
            else "stopped"
            if started_case
            else "not_started",
            "artifact_completeness": "complete"
            if complete_evidence and started_case
            else "incomplete"
            if started_case
            else "not_started",
            "expected_exit": [c5_expected_exit(row) for row in source_rows],
            "actual_exit": [outcomes[row.checkpoint] for row in source_rows],
            "request_counts": counts,
            "uncertainty": uncertainty,
            "observation": observed,
            "stages": stages,
            "response_observations": responses,
        }
    )
    require(
        not complete_case or (result is not None and result["exit"] == 0),
        "c5_result_outer_success",
    )
    return validate_c5_result(value, case)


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


def c5_artifact_metadata(
    artifacts: list[contract.JSON],
    snapshot_ranges: dict[str, tuple[int, int]],
    checkpoint_hashes: contract.Record,
) -> list[contract.JSON]:
    """Reference scanned snapshot details through their existing sealed manifests."""
    from contract import C5_SUITE_CONTRACT, JSON, mapping, require

    require(
        list(snapshot_ranges)
        == list(C5_SUITE_CONTRACT.checkpoint_ids[: len(snapshot_ranges)]),
        "c5_summary_checkpoint_prefix",
    )
    projected: list[JSON] = []
    cursor = 0
    for checkpoint, (start, stop) in snapshot_ranges.items():
        require(
            type(start) is int
            and type(stop) is int
            and cursor <= start <= stop < len(artifacts),
            "c5_summary_snapshot_range",
        )
        manifest = mapping(artifacts[stop])
        require(
            manifest.get("exists") is True
            and manifest.get("format") == "JSON"
            and manifest.get("sha256") == checkpoint_hashes.get(checkpoint)
            and checkpoint in checkpoint_hashes,
            "c5_summary_manifest_binding",
        )
        projected.extend(artifacts[cursor:start])
        # Every physical copy remains in artifacts for scanning and byte limits.
        # Keep final negative/incomplete observations visible as individual rows.
        projected.extend(
            item
            for item in artifacts[start:stop]
            if mapping(item)["check"] != "clear"
            or mapping(item)["completeness"] != "complete"
        )
        projected.append({**manifest, "logical_class": checkpoint + "_manifest"})
        cursor = stop + 1
    projected.extend(artifacts[cursor:])
    return projected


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
    created_names: list[str] = []
    verified_names: set[str] = set()
    stopped_at = "initial"
    record_hashes: Record = {"run_sha256": None, "summary_sha256": None}
    lifetime_records: list[JSON] = []
    all_artifacts: list[JSON] = []
    snapshot_ranges: dict[str, tuple[int, int]] = {}
    owned = cast(list[OwnedNamespace], [])
    checkpoint_records: dict[str, Record] = {}
    checkpoint_hashes: Record = {}
    sealed_registry: Record | None = None
    stage_copy_bytes: dict[str, int] = {}
    stage_scan_seconds: dict[str, float] = {}
    known_leaks: set[str] = set()
    c5_started: float | None = None

    def seal_lifecycle(instance: OwnedNamespace, delivered: list[JSON]) -> None:
        from artifact_scan import (
            copy_checkpoint_outputs,
            registry_extends,
            state_binding,
            verify_registry,
        )
        from contract import (
            C5_CASES,
            C5_CHECKPOINT_SCHEMA,
            C5_VARIANTS,
            C5_WINDOWS,
            CHECKPOINT_IDS,
            CHECKPOINT_SCHEMA,
            LIFECYCLE_FIXTURES,
            LIFECYCLE_WINDOWS,
            PRODUCERS,
            c5_command,
            digest,
            lifecycle_command,
            sync_directory,
            validate_checkpoint,
            validate_service_binding,
        )
        from synthetic_api import CREATE

        nonlocal sealed_registry
        case = string(instance.configuration["case_id"])
        is_c5 = suite.c5 and case in C5_CASES
        require(suite.lifecycle and (case == "LC" or is_c5), "checkpoint_owner")
        ordered = suite.checkpoint_ids
        require(len(checkpoint_records) < len(ordered), "checkpoint_exhausted")
        checkpoint = ordered[len(checkpoint_records)]
        if is_c5:
            CHECKPOINT_IDS = tuple(item for item in ordered if item.startswith(case))
        require(checkpoint in CHECKPOINT_IDS, "checkpoint_case_order")
        initial = checkpoint == (case + "0" if is_c5 else "LC0")
        row = (
            None
            if initial
            else (c5_command(checkpoint) if is_c5 else lifecycle_command(checkpoint))
        )
        stage_id = ("B" if is_c5 else "LC1") if row is None else row.stage
        stage = case + "_" + stage_id if is_c5 else stage_id
        if initial:
            sealed_registry = None
        outputs = instance.evidence / "outputs"
        inputs = instance.evidence / "inputs"
        folder = "c5" if is_c5 else "lifecycle"
        body = mapping(
            strict_json((outputs / folder / (checkpoint + ".json")).read_bytes()),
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
            )
            + (
                ("response_observations", "operation_result", "completion_state")
                if is_c5
                else ()
            ),
        )
        require(body["checkpoint_id"] == checkpoint, "checkpoint_boundary_order")
        provider_ran = CHECKPOINT_IDS.index(checkpoint) >= CHECKPOINT_IDS.index(
            case + "_B_validate" if is_c5 else "LC1_validate"
        )
        require(body["provider_ran"] is provider_ran, "checkpoint_provider_scope")
        previous_registry = mapping(body["previous_registry"])
        current_registry = verify_registry(inputs, body["registry"], case, c5=suite.c5)
        registry_extends(previous_registry, current_registry, c5=suite.c5)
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
        allow_empty = (
            is_c5 and body["operation_result"] != "pass"
        ) or CHECKPOINT_IDS.index(checkpoint) < CHECKPOINT_IDS.index(
            case + "_B_apply" if is_c5 else "LC1_apply"
        )
        ending_state: Record | None
        try:
            ending_state = state_binding(
                outputs / "work/terraform.tfstate", allow_empty=allow_empty
            )
        except (Invalid, OSError, ValueError):
            if not is_c5 or body["operation_result"] == "pass":
                raise
            ending_state = None
        require(ending_state == body["ending_state"], "checkpoint_state_original")
        incomplete_binding = ending_state is None
        predecessor = (
            None if initial else CHECKPOINT_IDS[CHECKPOINT_IDS.index(checkpoint) - 1]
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
                    and event["case_id"] == case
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
        expected_window = (C5_WINDOWS if is_c5 else LIFECYCLE_WINDOWS).get(
            checkpoint, ()
        )
        responses: list[JSON] = []
        operation_failed = is_c5 and body["operation_result"] != "pass"
        if is_c5 and row is not None:
            from artifact_scan import verify_c5_responses

            responses = verify_c5_responses(
                inputs,
                checkpoint,
                sequence(body["response_observations"]),
                {
                    key: string(value)
                    for key, value in mapping(
                        strict_json((inputs / "synthetic-inputs.json").read_bytes())
                    ).items()
                },
                complete=not operation_failed,
            )
        observed_window = (
            expected_window[: len(responses)] if operation_failed else expected_window
        )
        require(
            all(
                values[field] == len(observed_window)
                for field in ("received", "admitted", "completed")
            ),
            "checkpoint_receipts",
        )
        require(
            values["effects"]
            == sum(
                step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                for step in observed_window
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
            require(len(root_exits) == 1, "checkpoint_actual_engine_exit")
            actual_exit: Record = {
                "command_id": checkpoint,
                "exit": root_exits[0]["exit"],
                "signal": root_exits[0]["signal"],
                "not_started": False,
            }
            if is_c5:
                require(
                    encode(mapping(sequence(body["commands"])[0])["actual"])
                    == encode(actual_exit),
                    "c5_actual_exit_original",
                )
            require(
                operation_failed
                or (
                    root_exits[0]["exit"] == row.expected_exit
                    and root_exits[0]["signal"] is None
                ),
                "checkpoint_actual_engine_exit",
            )
        require(source_inventory(source, suite) == hashes, "checkpoint_source_changed")
        root = evidence / "checkpoints"
        if not root.exists():
            root.mkdir(mode=0o700)
        destination = root / checkpoint
        destination.mkdir(mode=0o700)
        if initial:
            registry_name = (
                case + "-initial-registry.json" if is_c5 else "initial-registry.json"
            )
            write_private(root / registry_name, encode(previous_registry))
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
            c5_case=case if is_c5 else None,
            operation_failed=operation_failed,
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
        manifest_value: Record = {
            "schema": C5_CHECKPOINT_SCHEMA if is_c5 else CHECKPOINT_SCHEMA,
            "run_id": run_id,
            "evidence_profile": PROFILE,
            "case_id": case,
            "checkpoint_id": checkpoint,
            "predecessor_manifest_sha256": (
                None if predecessor is None else checkpoint_hashes[predecessor]
            ),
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
            "uncertainty": uncertainties(provider_ran)
            + (
                [
                    {
                        "field": "ending_state",
                        "scope": checkpoint,
                        "reason": "required_evidence_unavailable",
                    }
                ]
                if incomplete_binding
                else []
            ),
            "validity": "invalid" if incomplete_binding else "valid",
            "omission": (
                "blocked"
                if incomplete_binding
                else "fail"
                if scanner.matches
                else "blocked"
                if operation_failed
                else "pass"
            ),
            "sealed": not incomplete_binding,
        }
        if is_c5:
            manifest_value.update(
                {
                    "stage_id": "initial" if initial else stage_id,
                    "variant": C5_VARIANTS[case],
                    "response_observations": responses,
                    "operation_result": "fail" if operation_failed else "pass",
                    "completion_state": (
                        "stopped" if operation_failed or scanner.matches else "complete"
                    ),
                }
            )
        manifest = validate_checkpoint(manifest_value, suite=suite)
        raw_manifest = encode(manifest)
        write_private(destination / "manifest.json", raw_manifest)
        sync_directory(destination)
        sync_directory(root)
        require(
            (destination / "manifest.json").read_bytes() == raw_manifest
            and verify_registry(inputs, current_registry, case, c5=suite.c5)
            == current_registry,
            "checkpoint_seal_readback",
        )
        if is_c5:
            for selected_case in C5_CASES:
                retained_roots = [
                    evidence / selected_case,
                    *(
                        child
                        for child in root.iterdir()
                        if child.is_dir() and child.name.startswith(selected_case)
                    ),
                ]
                retained_size = sum(
                    path.stat().st_size
                    for retained in retained_roots
                    if retained.exists()
                    for path in retained.rglob("*")
                    if path.is_file() and not path.is_symlink()
                )
                initial_registry = root / (selected_case + "-initial-registry.json")
                if initial_registry.exists():
                    retained_size += initial_registry.stat().st_size
                require(retained_size <= 134217728, "c5_case_retention_limit")
            # Four disjoint case limits imply the fixed 512 MiB C5 group limit.
            require(
                sum(
                    path.stat().st_size
                    for path in evidence.rglob("*")
                    if path.is_file() and not path.is_symlink()
                )
                <= 1610612736,
                "c5_suite_retention_limit",
            )
        manifest_hash = digest(sha256(raw_manifest))
        budget.seal_checkpoint(
            checkpoint,
            manifest_hash,
            values,
            sha256(encode(current_registry)),
            actual_exit=actual_exit if is_c5 and row is not None else None,
        )
        checkpoint_records[checkpoint] = manifest
        checkpoint_hashes[checkpoint] = manifest_hash
        sealed_registry = current_registry
        disposition = "blocked" if scanner.matches or operation_failed else "sealed"
        instance.send(
            {
                disposition: checkpoint,
                "manifest_sha256": manifest_hash,
                "registry_sha256": sha256(encode(current_registry)),
            }
        )

    suite_canaries: dict[str, str] = {}
    final_scan_started: float | None = None
    canonical_complete = False

    def final_lifecycle_scans(*, stopped: bool = False) -> None:
        from artifact_scan import (
            registry_extends,
            verify_c5_responses,
            verify_registry,
            verify_snapshot_copy,
        )
        from contract import (
            C5_CASES,
            c5_command,
            lifecycle_command,
            relative_path,
            validate_checkpoint,
        )

        nonlocal final_scan_started, canonical_complete
        require(suite.lifecycle and not owned, "canonical_scan_before_reap")
        require(not stopped or suite.c5, "canonical_failure_profile")
        if final_scan_started is None:
            final_scan_started = time.monotonic()
        checkpoints = (
            suite.checkpoint_ids[: len(checkpoint_records)]
            if stopped
            else suite.checkpoint_ids
        )
        require(
            list(checkpoint_records) == list(checkpoints), "canonical_checkpoint_prefix"
        )
        case_names = (
            tuple(created_names)
            if stopped
            else (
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
            + (C5_CASES if suite.c5 else ())
        )
        case_canaries: dict[str, dict[str, str]] = {}
        for name in case_names:
            values = mapping(
                strict_json(
                    (evidence / name / "inputs/synthetic-inputs.json").read_bytes()
                )
            )
            case_canaries[name] = {key: string(value) for key, value in values.items()}
            for channel, value in values.items():
                suite_canaries[name + "_" + channel] = string(value)
        all_artifacts.clear()
        snapshot_ranges.clear()
        physical_bytes = 0
        compatibility_bytes = 0
        c5_bytes = {case: 0 for case in C5_CASES}
        final_registries: dict[str, Record] = {}
        lifecycle_original_seconds = 0.0
        for name in case_names:
            case_scan_started = time.monotonic()
            if suite.c5:
                require(
                    case_scan_started - final_scan_started <= 120,
                    "c5_canonical_deadline",
                )
            root = evidence / name
            result = mapping(strict_json((root / "result.json").read_bytes()))
            case = string(result["case_id"])
            registry = verify_registry(
                root / "inputs", result["input_registry"], case, c5=suite.c5
            )
            final_registries[name] = registry
            scan_canaries = dict(suite_canaries)
            if case == "Q3":
                scan_canaries.update(
                    {key: case_canaries[name][key] for key in ("old", "new")}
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
            if case in C5_CASES:
                c5_bytes[case] += retained
            elif case != "LC":
                compatibility_bytes += retained
            else:
                lifecycle_original_seconds = time.monotonic() - case_scan_started
            all_artifacts.extend(records)
        require(compatibility_bytes <= 536870912, "canonical_compatibility_retention")
        started = time.monotonic()
        stage_scanners: dict[str, Scanner] = {}
        root = evidence / "checkpoints"
        initial_registries = (
            ("initial-registry.json",) if "LC0" in checkpoints else ()
        ) + (
            tuple(
                case + "-initial-registry.json"
                for case in C5_CASES
                if case + "0" in checkpoints
            )
            if suite.c5
            else ()
        )
        actual_checkpoints = (
            {path.name for path in root.iterdir()} if root.exists() else set()
        )
        require(
            actual_checkpoints == {*checkpoints, *initial_registries},
            "canonical_checkpoint_inventory",
        )
        previous_hash: JSON = None
        previous_registry: Record | None = None
        for checkpoint in checkpoints:
            require(time.monotonic() - started <= 120, "canonical_lifecycle_deadline")
            if suite.c5:
                require(
                    time.monotonic() - final_scan_started <= 120,
                    "c5_canonical_deadline",
                )
            is_c5 = checkpoint.startswith("C5")
            case = checkpoint[:3] if is_c5 else "LC"
            initial = checkpoint == case + "0"
            if initial:
                previous_hash = None
                registry_name = (
                    case + "-initial-registry.json"
                    if is_c5
                    else "initial-registry.json"
                )
                previous_registry = mapping(
                    strict_json((root / registry_name).read_bytes())
                )
            stage = (
                case + "_" + ("B" if initial else c5_command(checkpoint).stage)
                if is_c5
                else "LC1"
                if initial
                else lifecycle_command(checkpoint).stage
            )
            scanner = stage_scanners.setdefault(stage, Scanner(suite_canaries))
            folder = root / checkpoint
            raw = (folder / "manifest.json").read_bytes()
            record = validate_checkpoint(strict_json(raw), suite=suite)
            require(
                sha256(raw) == checkpoint_hashes[checkpoint]
                and record["predecessor_manifest_sha256"] == previous_hash
                and record == checkpoint_records[checkpoint],
                "canonical_checkpoint_chain",
            )
            previous_hash = sha256(raw)
            generation = mapping(
                strict_json((folder / "input-registry.json").read_bytes())
            )
            require(previous_registry is not None, "canonical_registry_initial")
            assert previous_registry is not None
            registry_extends(previous_registry, generation, c5=suite.c5)
            registry_extends(generation, final_registries[case], c5=suite.c5)
            require(
                mapping(record["input_binding"])["registry_sha256"]
                == sha256(encode(previous_registry)),
                "canonical_registry_binding",
            )
            previous_registry = generation
            if is_c5 and not initial:
                verify_c5_responses(
                    evidence / case / "inputs",
                    checkpoint,
                    sequence(record["response_observations"]),
                    case_canaries[case],
                    complete=record["completion_state"] == "complete",
                )
            checkpoint_bytes = 0
            snapshot_start = len(all_artifacts)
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
                checkpoint_bytes += integer(copied_record["bytes"])
            require(
                {str(path.relative_to(folder)) for path in folder.rglob("*")}
                == expected_files,
                "canonical_snapshot_extra_or_missing",
            )
            snapshot_stop = len(all_artifacts)
            for name in ("manifest.json", "input-registry.json"):
                metadata = scanner.artifact(folder / name)
                all_artifacts.append(metadata)
                checkpoint_bytes += integer(metadata["bytes"])
                if suite.c5 and name == "manifest.json":
                    require(
                        metadata["sha256"] == checkpoint_hashes[checkpoint],
                        "c5_canonical_manifest_projection_binding",
                    )
                    snapshot_ranges[checkpoint] = (snapshot_start, snapshot_stop)
            physical_bytes += checkpoint_bytes
            if is_c5:
                c5_bytes[case] += checkpoint_bytes
            known_leaks.update(scanner.matches)
        scanner = Scanner(suite_canaries)
        for path in (
            *(root / name for name in initial_registries),
            evidence / "custody.json",
        ):
            metadata = scanner.artifact(path)
            all_artifacts.append(metadata)
            retained_bytes = integer(metadata["bytes"])
            physical_bytes += retained_bytes
            if path.name.startswith("C5"):
                c5_bytes[path.name[:3]] += retained_bytes
        known_leaks.update(scanner.matches)
        if suite.c5:
            require(
                list(snapshot_ranges) == list(checkpoints),
                "c5_summary_snapshot_inventory",
            )
            require(
                all(size <= 134217728 for size in c5_bytes.values())
                and sum(c5_bytes.values()) <= 536870912,
                "c5_canonical_retention",
            )
            require(
                time.monotonic() - final_scan_started <= 120, "c5_canonical_deadline"
            )
            required_roots = {*case_names, "custody.json"}
            if root.exists():
                required_roots.add("checkpoints")
            require(
                {path.name for path in evidence.iterdir()} == required_roots,
                "c5_canonical_root_inventory",
            )
        else:
            require(
                time.monotonic() - started + lifecycle_original_seconds <= 120,
                "canonical_final_scan",
            )
        require(
            physical_bytes <= 1610612736 and time.monotonic() - suite_started <= 3000,
            "canonical_suite_limits",
        )
        canonical_complete = True
        if known_leaks and not stopped:
            raise Failure("canonical_lifecycle_forbidden_persistence")

    def create_case(
        name: str,
        case_id: str,
        mode: str = "case",
        peer_port: int | None = None,
        fault: str | None = None,
    ) -> OwnedNamespace:
        """Start only a source-owned case after the suite reservation is durable."""
        nonlocal stopped_at
        stopped_at = case_id
        require(name not in created_names, "duplicate_case_admission")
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
        from contract import C5_VARIANTS, packet_suite

        if suite.c5:
            configuration.update(
                {
                    "stage_id": None,
                    "variant": C5_VARIANTS.get(case_id, "not_applicable"),
                }
            )
        packet_suite(configuration)
        instance = OwnedNamespace(
            bundle, source, case_root, configuration=configuration
        )
        owned.append(instance)
        created_names.append(name)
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
                nonlocal active_command, command_started, fault_seen, paused, stopped_at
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
                    from contract import C5_CASES

                    credential_case = case == "LC" or (suite.c5 and case in C5_CASES)
                    if (
                        suite.lifecycle
                        and credential_case
                        and kind == "artifact_checked"
                        and event["producer_id"] == "scanner"
                        and admit
                        and not known_leaks
                        and len(checkpoint_records) < len(suite.checkpoint_ids)
                    ):
                        next_checkpoint = suite.checkpoint_ids[len(checkpoint_records)]
                        initial_checkpoint = "LC0" if case == "LC" else case + "0"
                        if next_checkpoint.startswith(case) and (
                            event["checkpoint_id"] == next_checkpoint
                            or (
                                next_checkpoint == initial_checkpoint
                                and event["checkpoint_id"] is None
                            )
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
                                stopped_at = checkpoint if credential_case else case
                            instance.send(
                                {"release": checkpoint if credential_case else command}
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
                suite_deadline = now - suite_started > (
                    3000 if suite.lifecycle and c5_started is not None else 900
                )
                if c5_started is not None:
                    suite_deadline |= now - c5_started > 1200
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
        if suite.c5 and instance.configuration["mode"] == "case":
            results[string(instance.configuration["case_id"])] = result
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
            <= (1610612736 if suite.c5 else 536870912),
            "suite_artifact_limit",
        )
        all_artifacts.extend(final_artifacts)
        result["artifacts"] = final_artifacts
        known_leaks.update(scanner.matches)
        verified_names.add(instance.evidence.name)
        if scanner.matches or (result.get("exit") == 1 and not expected_fault):
            from contract import C5_CASES

            if suite.c5 and instance.configuration["case_id"] in C5_CASES:
                raise Failure(
                    "c5_normal_output_match"
                    if scanner.matches
                    else "c5_operation_mismatch"
                )
            raise Failure("forbidden_persistence_or_semantic_failure")
        return result

    def compatibility_failure_result(name: str, stage: str | None = None) -> Record:
        from contract import (
            CLIENT_COUNTERS,
            COMMAND_IDS,
            LIFECYCLE_COMMANDS,
            c5_count_evidence,
            validate_exit,
        )

        current = budget.current
        require(current is not None, "c5_result_without_admission")
        assert current is not None
        admissions = [
            mapping(item)
            for item in sequence(current["checkpoint_admissions"])
            if mapping(item)["case_id"] == name
        ]
        identity = stage or name
        expected: list[JSON] = []
        if name == "LC":
            expected = [
                {
                    "command_id": row.checkpoint,
                    "exit": row.expected_exit,
                    "signal": None,
                    "not_started": False,
                }
                for row in LIFECYCLE_COMMANDS
                if stage is None or row.stage == stage
            ]
        elif name in ("Q1", "Q2"):
            expected = [
                {
                    "command_id": command,
                    "exit": 2
                    if command == "plan"
                    else 1
                    if name == "Q2" and command == "apply"
                    else 0,
                    "signal": None,
                    "not_started": False,
                }
                for command in COMMAND_IDS
            ]
        indexed = {
            string(item["checkpoint_id"] if name == "LC" else item["command_id"]): item
            for item in admissions
        }
        actual: list[JSON] = []
        for scheduled in expected:
            command = string(mapping(scheduled)["command_id"])
            if command in indexed:
                item = mapping(indexed[command]["actual_exit"])
                outcome = {**item, "command_id": command}
                validate_exit(outcome)
                actual.append(outcome)
            else:
                actual.append(
                    {
                        "command_id": command,
                        "exit": None,
                        "signal": None,
                        "not_started": True,
                    }
                )
        started = any(mapping(item)["not_started"] is False for item in actual) or (
            stage in (None, "LC1")
            and any(
                created == name or created.startswith(name + "-")
                for created in created_names
            )
        )
        provider_ran = any(
            mapping(item)["not_started"] is False
            and any(
                string(mapping(item)["command_id"]) == command
                or string(mapping(item)["command_id"]).endswith("_" + command)
                for command in COMMAND_IDS[3:]
            )
            for item in actual
        )
        values = counters(provider_ran)
        if started:
            for field in COUNTERS:
                if field not in CLIENT_COUNTERS:
                    values[field] = None
        _, uncertainty = c5_count_evidence(values, provider_ran, "invalid", identity)
        if started:
            uncertainty.append(
                {
                    "field": "observation",
                    "scope": identity,
                    "reason": "required_evidence_unavailable",
                }
            )
        return {
            "id": identity,
            "validity": "invalid",
            "omission": "blocked",
            "control_result": "not_applicable" if name in ("Q1", "LC") else "fail",
            "expected_exit": expected,
            "actual_exit": actual,
            "request_counts": values,
            "uncertainty": uncertainty,
            "artifact_completeness": "incomplete" if started else "not_started",
            "safe_findings": [
                "required_evidence_unavailable" if started else "not_started"
            ],
            "observation": None,
        }

    def terminal_record(status: str, reason: str, complete_evidence: bool) -> Record:
        from contract import (
            BUDGET_FIELDS,
            C5_ALL_COMMAND_IDS,
            C5_TERMINAL_SCHEMA,
            C5_TERMINATION_CASES,
            validate_c5_terminal,
        )

        current = budget.current
        require(current is not None, "c5_terminal_without_admission")
        assert current is not None
        admitted = {
            string(mapping(item)["checkpoint_id"])
            for item in sequence(current["checkpoint_admissions"])
        }
        counts: Record = {
            field: aggregate[field] if complete_evidence else None
            for field in BUDGET_FIELDS
        }
        references: list[JSON] = []
        for name in C5_TERMINATION_CASES:
            path = evidence / name / "outer-lifetime.json"
            if path.is_file():
                lifetime = mapping(strict_json(path.read_bytes()))
                require(
                    not complete_evidence
                    or (
                        lifetime.get("all_owned_dead") is True
                        and lifetime.get("reap_complete") is True
                        and lifetime.get("namespace_identified") is True
                    ),
                    "c5_terminal_incomplete_lifetime",
                )
                references.append(name + "/outer-lifetime.json")
        value: Record = {
            "schema": C5_TERMINAL_SCHEMA,
            "suite": SUITE,
            "evidence_profile": PROFILE,
            "run_id": run_id,
            "status": status,
            "stopped_at": None if status == "valid_pass" else stopped_at,
            "reason": reason,
            "operation_result": "pass"
            if status == "valid_pass"
            else "fail"
            if status == "valid_fail"
            else "blocked",
            "omission": "pass"
            if status == "valid_pass"
            else "fail"
            if status == "valid_fail" and known_leaks
            else "blocked",
            "evidence_complete": complete_evidence,
            "counts": counts,
            "unknown_fields": [
                field for field in BUDGET_FIELDS if counts[field] is None
            ],
            "completed_checkpoints": [
                name for name in suite.checkpoint_ids if name in checkpoint_hashes
            ],
            "unstarted_commands": [
                name for name in C5_ALL_COMMAND_IDS if name not in admitted
            ],
            "termination_refs": references,
            "run_sha256": record_hashes["run_sha256"],
            "summary_sha256": record_hashes["summary_sha256"],
        }
        return validate_c5_terminal(value)

    def build_records(complete: bool) -> tuple[Record, Record]:
        from contract import (
            C5_CASES,
            C5_CHECKPOINT_IDS,
            CLIENT_COUNTERS,
            LIFECYCLE_SUITE_CONTRACT,
        )

        current = budget.current
        require(current is not None, "c5_records_without_reservation")
        assert current is not None
        admissions = sequence(current.get("checkpoint_admissions", []))
        cases: list[JSON] = []
        totals = counters(True)
        compatibility_names = LIFECYCLE_SUITE_CONTRACT.cases if suite.c5 else CASE_IDS
        for name in compatibility_names:
            if suite.c5 and name not in verified_names:
                require(not complete, "c5_complete_missing_compatibility")
                cases.append(compatibility_failure_result(name))
                continue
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
            "artifact_metadata": c5_artifact_metadata(
                all_artifacts, snapshot_ranges, checkpoint_hashes
            )
            if suite.c5
            else all_artifacts,
            "residual_gates": list(RESIDUAL_GATES),
        }
        if suite.lifecycle:
            from contract import LIFECYCLE_STAGES

            stages: list[JSON] = []
            for stage in LIFECYCLE_STAGES:
                if suite.c5 and "LC" not in verified_names:
                    stages.append(compatibility_failure_result("LC", stage))
                    continue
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
        if suite.c5:
            summary["c5_results"] = [
                c5_case_result(
                    case,
                    results.get(case),
                    checkpoint_records,
                    admissions,
                    namespace_started=case in created_names,
                    verified=case in verified_names,
                )
                for case in C5_CASES
            ]
            summary["completion_state"] = "complete" if complete else "stopped"
            summary["terminal_ref"] = "terminal.json"
            residual: list[JSON] = [gate for gate in RESIDUAL_GATES]
            if not complete:
                residual.append("C5_runtime_blocked")
            summary["residual_gates"] = residual
            all_cases = cases + sequence(summary["c5_results"])
            provider_ran = any(
                mapping(mapping(case)["request_counts"])["attempted"] is None
                for case in all_cases
            )
            totals = counters(provider_ran)
            for field in COUNTERS:
                if field not in CLIENT_COUNTERS:
                    values_by_case = [
                        mapping(mapping(case)["request_counts"])[field]
                        for case in all_cases
                    ]
                    totals[field] = (
                        None
                        if any(item is None for item in values_by_case)
                        else sum(integer(item) for item in values_by_case)
                    )
            uncertainty = uncertainties(provider_ran, "aggregate") + [
                {
                    "field": field,
                    "scope": "aggregate",
                    "reason": "required_evidence_unavailable",
                }
                for field in COUNTERS
                if field not in CLIENT_COUNTERS and totals[field] is None
            ]
            summary["totals"] = {
                "request_counts": totals,
                "client_stage_counts": client_stages(provider_ran),
                "uncertainty": uncertainty,
            }
        validate_summary(strict_json(encode(summary)) if suite.c5 else summary, suite)
        if suite.c5 and not complete:
            # A missing early endpoint can prevent a run record while the closed
            # summary remains independently producible. Publish it once before
            # attempting the endpoint-dependent record; retain its actual hash.
            path = evidence / "summary.json"
            if not path.exists():
                require(
                    final_scan_started is not None
                    and time.monotonic() - final_scan_started <= 120
                    and time.monotonic() - suite_started <= 3000,
                    "c5_failure_finalization_deadline",
                )
                raw = encode(summary)
                write_private(path, raw)
                require(path.read_bytes() == raw, "c5_failure_record_readback")
                record_hashes["summary_sha256"] = sha256(raw)
                scanner = Scanner(suite_canaries)
                scanner.artifact(path)
                known_leaks.update(scanner.matches)
        endpoint_case = "LC" if suite.lifecycle else "Q1"
        if suite.c5 and endpoint_case not in created_names:
            endpoint_case = next(
                name
                for name in ("Q1", "Q2", "Q0", "Q3", "Q4-server_sequence")
                if (evidence / name / "inputs/endpoint.json").is_file()
            )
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
                results[name]["isolation"]
                for name in CASE_IDS
                if not suite.c5 or name in results
            ],
            "endpoint": endpoint,
            "artifact_expectations": {
                name: results[name]["required_artifacts"] if name in results else []
                for name in CASE_IDS
            },
            "budgets": BUDGETS,
        }
        if suite.lifecycle:
            from contract import CHECKPOINT_IDS, suite_budgets

            run.update(
                {
                    "grant_binding": {
                        "grant": suite.grant,
                        "baseline": BASELINE,
                        "contract_blob": suite.contract_blob,
                        "source_hashes": hashes,
                        "bundle_manifest_hash": bundle_hash,
                    },
                    "checkpoint_ids": list(CHECKPOINT_IDS),
                    "checkpoint_manifests": {
                        name: value
                        for name, value in checkpoint_hashes.items()
                        if name in CHECKPOINT_IDS
                    },
                    "budgets": suite_budgets(suite),
                }
            )
        if suite.c5:
            run.update(
                {
                    "c5_checkpoint_ids": list(C5_CHECKPOINT_IDS),
                    "c5_checkpoint_manifests": {
                        name: value
                        for name, value in checkpoint_hashes.items()
                        if name in C5_CHECKPOINT_IDS
                    },
                    "case_endpoints": {
                        case: strict_json(
                            (evidence / case / "inputs/endpoint.json").read_bytes()
                        )
                        for case in C5_CASES
                        if case in created_names
                    },
                    "completion_state": "complete" if complete else "stopped",
                    "terminal_ref": "terminal.json",
                }
            )
        validate_run(run, suite)
        return run, summary

    def finalize_c5_failure(exc: BaseException) -> int:
        from contract import C5_FINDINGS, sync_directory

        failure = exc
        # Ownership alone is not a negative-evidence verdict. Stop every owned
        # family first, then require the same actual reconciliation and custody
        # as the ordinary completed-case path before retaining Valid Fail.
        for instance in list(owned):
            try:
                lifetime = instance.terminate()
                instance.close_pipes()
                lifetime_records.append(lifetime)
                path = instance.evidence / "outer-lifetime.json"
                if not path.exists():
                    write_private(path, encode(lifetime))
            except (Invalid, OSError, ValueError, RuntimeError):
                lifetime_records.append(
                    {"all_owned_dead": None, "reap_complete": False}
                )
                failure = Invalid("termination_evidence_incomplete")
            owned.remove(instance)
        if not canonical_complete and final_scan_started is None:
            # Preserve the first scan prefix. A failed canonical pass must not
            # restart under the same finalization deadline and erase its record.
            try:
                final_lifecycle_scans(stopped=True)
            except (
                Failure,
                Invalid,
                OSError,
                ValueError,
                KeyError,
                TypeError,
                RuntimeError,
            ):
                failure = Invalid("c5_failure_canonical_incomplete")
        try:
            if not all(
                (evidence / name).is_file() for name in ("run.json", "summary.json")
            ):
                run, summary = build_records(False)
                for name, value in (("run", run), ("summary", summary)):
                    path = evidence / (name + ".json")
                    if not path.exists():
                        raw = encode(value)
                        write_private(path, raw)
                        require(path.read_bytes() == raw, "c5_failure_record_readback")
                        record_hashes[name + "_sha256"] = sha256(raw)
            scanner = Scanner(suite_canaries)
            for name in ("run", "summary"):
                path = evidence / (name + ".json")
                if path.is_file():
                    raw = path.read_bytes()
                    if name == "run":
                        validate_run(strict_json(raw), suite)
                    else:
                        validate_summary(strict_json(raw), suite)
                    record_hashes[name + "_sha256"] = sha256(raw)
                    scanner.artifact(path)
            known_leaks.update(scanner.matches)
            require(
                final_scan_started is not None
                and time.monotonic() - final_scan_started <= 120
                and time.monotonic() - suite_started <= 3000,
                "c5_failure_finalization_deadline",
            )
        except (
            Failure,
            Invalid,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
            StopIteration,
        ):
            failure = Invalid("c5_failure_records_incomplete")
        complete_evidence = (
            isinstance(failure, Failure)
            and canonical_complete
            and all(name in verified_names for name in created_names)
            and reconciled_counts == aggregate
            and all(value is not None for value in record_hashes.values())
        )
        quarantine_persisted = False
        try:
            budget.quarantine(counts_complete=complete_evidence)
            quarantine_persisted = True
        except (Invalid, OSError):
            failure = Invalid("budget_quarantine_incomplete")
            complete_evidence = False
        status = "valid_fail" if complete_evidence else "invalid"
        reason = (
            str(failure)
            if complete_evidence and str(failure) in C5_FINDINGS
            else "c5_operation_mismatch"
            if complete_evidence
            else "c5_evidence_incomplete"
        )
        terminal_written = False
        try:
            terminal = terminal_record(status, reason, complete_evidence)
            scanner = Scanner(suite_canaries)
            path = evidence / "terminal.json"
            raw = encode(terminal)
            if path.exists():
                # Preserve the pre-settlement terminal before a failed final hash
                # or ledger publication replaces its disposition. Neither outer
                # run nor summary is rewritten, and no grant is reopened.
                previous = evidence / "terminal-before-failure.json"
                write_private(previous, path.read_bytes())
                scanner.artifact(previous)
                pending = evidence / "terminal-failure.pending"
                write_private(pending, raw)
                scanner.artifact(pending)
                os.replace(pending, path)
            else:
                write_private(path, raw)
            sync_directory(evidence)
            require(path.read_bytes() == raw, "c5_terminal_readback")
            scanner.artifact(path)
            known_leaks.update(scanner.matches)
            require(
                sum(
                    path.stat().st_size
                    for path in evidence.rglob("*")
                    if path.is_file() and not path.is_symlink()
                )
                <= 1610612736
                and final_scan_started is not None
                and time.monotonic() - final_scan_started <= 120
                and time.monotonic() - suite_started <= 3000,
                "c5_failure_retention_or_deadline",
            )
            terminal_written = True
        except (
            Failure,
            Invalid,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
        ):
            failure = Invalid("c5_failure_terminal_incomplete")
            complete_evidence = False
        current = budget.current
        failure_value: Record = {
            "validity": "valid" if complete_evidence else "invalid",
            "omission": "fail" if complete_evidence and known_leaks else "blocked",
            "exit": 1 if complete_evidence else 2,
            "safe_code": str(failure)
            if isinstance(failure, (Failure, Invalid))
            else "required_evidence_invalid",
            "primary_safe_code": str(exc)
            if isinstance(exc, (Failure, Invalid))
            else "required_evidence_invalid",
            "finalization_elapsed_ms": None
            if final_scan_started is None
            else int((time.monotonic() - final_scan_started) * 1000),
            "profile": PROFILE,
            "source_commit": BASELINE,
            "completed_cases": [name for name in CASE_IDS if name in verified_names],
            "owned_lifetimes": lifetime_records,
            "checkpoint_manifests": checkpoint_hashes,
            "command_admissions": []
            if current is None
            else current["checkpoint_admissions"],
            "known_leak_channels": [name for name in sorted(known_leaks)],
            "grant_status": None if current is None else budget.status_projection(),
            "quarantine_persisted": quarantine_persisted,
            "terminal_produced": terminal_written,
            "record_hashes": record_hashes,
        }
        try:
            path = evidence / "failure.json"
            write_private(path, encode(failure_value))
            Scanner(suite_canaries).artifact(path)
            sync_directory(evidence)
        except (
            Failure,
            Invalid,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
        ):
            complete_evidence = False
        print(
            "C5 Failed: complete negative evidence retained; grant quarantined."
            if complete_evidence
            else "C5 Invalid: required evidence or quarantine persistence incomplete."
        )
        return 1 if complete_evidence else 2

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
            all(
                "Q4-" + name in verified_names
                for name in (
                    "server_sequence",
                    "capture_loss",
                    "lifetime_overflow",
                    "stubborn",
                )
            ),
            "q4_required_controls",
        )
        verified_names.add("Q4")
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
            if suite.c5:
                from contract import C5_CASES

                c5_started = time.monotonic()
                for case in C5_CASES:
                    require(time.monotonic() - c5_started <= 1200, "c5_group_deadline")
                    results[case] = drive(create_case(case, case))
                require(
                    list(checkpoint_records) == list(suite.checkpoint_ids),
                    "missing_c5_checkpoint",
                )
            stopped_at = "finalization"
            final_lifecycle_scans()
        require(source_inventory(source, suite) == hashes, "executed_source_changed")
        run, summary = build_records(True)
        for name, value in (("run", run), ("summary", summary)):
            raw = encode(value)
            path = evidence / (name + ".json")
            write_private(path, raw)
            require(path.read_bytes() == raw, "canonical_record_readback")
            record_hashes[name + "_sha256"] = sha256(raw)
        if suite.lifecycle:
            scanner = Scanner(suite_canaries)
            terminal_bytes = 0
            for name in ("run.json", "summary.json"):
                terminal_bytes += integer(scanner.artifact(evidence / name)["bytes"])
            if scanner.matches:
                raise Failure("terminal_record_canary_persistence")
            if suite.c5:
                require(
                    reconciled_counts == aggregate,
                    "c5_terminal_measured_reconciliation",
                )
                terminal = terminal_record("valid_pass", "c5_complete", True)
                write_private(evidence / "terminal.json", encode(terminal))
                terminal_bytes += integer(
                    scanner.artifact(evidence / "terminal.json")["bytes"]
                )
                require(
                    final_scan_started is not None
                    and time.monotonic() - final_scan_started <= 120,
                    "c5_canonical_and_terminal_deadline",
                )
                if scanner.matches:
                    raise Failure("c5_normal_output_match")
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
        StopIteration,
    ) as exc:
        if suite.c5:
            return finalize_c5_failure(exc)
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
