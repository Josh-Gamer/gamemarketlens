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
    b2: bool = False,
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
        b2_admitted_exit,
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
        validate_b2_actual_exit,
        validate_c5_result,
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
            outcome = (
                b2_admitted_exit(
                    row.checkpoint, admitted[row.checkpoint]["actual_exit"]
                )
                if b2
                else mapping(admitted[row.checkpoint]["actual_exit"])
            )
        else:
            outcome = c5_expected_exit(row, not_started=True)
        validate_b2_actual_exit(
            outcome, incomplete=b2 and case == "C5C" and not verified
        )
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
        validate_c5_result(value, case, stage, b2=b2)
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
    return validate_c5_result(value, case, b2=b2)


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
    *,
    b2: bool = False,
    b2u: bool = False,
    retained_failure: bool = False,
) -> list[contract.JSON]:
    """Project bound copies; stopped key-material summaries retain invalid evidence."""
    from contract import (
        B2_SUITE_CONTRACT,
        B2U_SUITE_CONTRACT,
        C5_SUITE_CONTRACT,
        JSON,
        mapping,
        require,
    )

    require(
        type(b2) is bool and type(b2u) is bool and not (b2 and b2u),
        "artifact_projection_profile",
    )
    require(
        type(retained_failure) is bool and (not retained_failure or b2 or b2u),
        "artifact_projection_failure_profile",
    )
    selected = (
        B2U_SUITE_CONTRACT if b2u else B2_SUITE_CONTRACT if b2 else C5_SUITE_CONTRACT
    )
    require(
        list(snapshot_ranges) == list(selected.checkpoint_ids[: len(snapshot_ranges)]),
        "b2_summary_checkpoint_prefix" if b2 else "c5_summary_checkpoint_prefix",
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
        unscanned_manifest = (
            retained_failure
            and manifest.get("logical_class") == "unverified_retained_original"
            and manifest.get("format") == "unparsed_original"
            and manifest.get("check") == "invalid"
            and manifest.get("completeness") == "incomplete"
        )
        require(
            manifest.get("exists") is True
            and (manifest.get("format") == "JSON" or unscanned_manifest)
            and manifest.get("sha256") == checkpoint_hashes.get(checkpoint)
            and checkpoint in checkpoint_hashes
            and (
                not (b2 or b2u)
                or unscanned_manifest
                or (
                    manifest.get("check") == "clear"
                    and manifest.get("completeness") == "complete"
                )
            ),
            "c5_summary_manifest_binding",
        )
        projected.extend(artifacts[cursor:start])
        # Every physical copy remains in artifacts for scanning and byte limits.
        # Keep all observed matches and decode failures individually visible.
        # Only physical copies bound by b2_retained_final_projection that never
        # reached canonical inspection use the explicitly incomplete manifest.
        projected.extend(
            item
            for item in artifacts[start:stop]
            if (
                mapping(item)["check"] != "clear"
                or mapping(item)["completeness"] != "complete"
            )
            and not (
                retained_failure
                and mapping(item)["logical_class"] == "unverified_retained_original"
                and mapping(item)["format"] == "unparsed_original"
                and mapping(item)["check"] == "invalid"
                and mapping(item)["completeness"] == "incomplete"
            )
        )
        incomplete_copies = retained_failure and any(
            mapping(item)["completeness"] == "incomplete"
            for item in artifacts[start:stop]
        )
        projected.append(
            {
                **manifest,
                "logical_class": checkpoint + "_manifest",
                **(
                    {"check": "invalid", "completeness": "incomplete"}
                    if incomplete_copies and manifest["check"] != "match"
                    else {}
                ),
            }
        )
        cursor = stop + 1
    projected.extend(artifacts[cursor:])
    return projected


def b2_retained_final_projection(
    evidence: Path,
    bundle: Path,
    retained: dict[str, contract.Record],
    checkpoints: dict[str, contract.Record],
    checkpoint_hashes: contract.Record,
    verified_ranges: dict[str, tuple[int, int]],
    *,
    b2u: bool = False,
    deadline: float | None = None,
) -> tuple[
    list[contract.JSON],
    dict[str, tuple[int, int]],
    dict[str, contract.Record],
    contract.Record,
]:
    """Keep the first scan prefix and represent every remaining physical original."""
    from contract import (
        B2_CHECKPOINT_IDS,
        B2_SUITE_CONTRACT,
        B2U_CHECKPOINT_IDS,
        B2U_SUITE_CONTRACT,
        JSON,
        Record,
        b2_final_inventory,
        b2u_final_inventory,
        integer,
        mapping,
        relative_path,
        require,
        sequence,
        validate_b2_manifest_ref,
        validate_b2u_manifest_ref,
    )

    require(type(b2u) is bool, "b2_retained_profile")
    selected = B2U_SUITE_CONTRACT if b2u else B2_SUITE_CONTRACT
    key_checkpoints = B2U_CHECKPOINT_IDS if b2u else B2_CHECKPOINT_IDS
    require(
        list(checkpoints) == list(selected.checkpoint_ids[: len(checkpoints)]),
        "b2_retained_checkpoint_prefix",
    )
    if b2u:
        require(deadline is not None, "b2u_retained_deadline_required")
        assert deadline is not None
        physical = b2u_final_inventory(evidence, bundle, deadline=deadline)
    else:
        physical = b2_final_inventory(evidence, bundle)
    artifacts: list[JSON] = []
    ranges: dict[str, tuple[int, int]] = {}
    references: dict[str, Record] = {}
    consumed: set[str] = set()

    def append(name: str, expected: bool = True) -> Record:
        require(name not in consumed, "b2_retained_duplicate_owner")
        consumed.add(name)
        observed = mapping(physical[name]) if name in physical else None
        prior = retained.get((evidence / name).absolute().as_posix())
        if (
            prior is not None
            and observed is not None
            and (
                prior["exists"] is True
                and prior["bytes"] == observed["bytes"]
                and prior["sha256"] == observed["sha256"]
            )
        ):
            metadata = dict(prior)
        else:
            metadata = {
                "logical_class": "unverified_retained_original",
                "expected": expected,
                "exists": observed is not None,
                "bytes": None if observed is None else observed["bytes"],
                "sha256": None if observed is None else observed["sha256"],
                "format": "unparsed_original",
                "check": "invalid",
                "completeness": "incomplete",
            }
            if prior is not None and (
                prior["check"] == "match" or prior["completeness"] == "incomplete"
            ):
                artifacts.append(dict(prior))
        artifacts.append(metadata)
        return metadata

    snapshot_names = {
        relative_path(mapping(item)["copy_path"])
        for record in checkpoints.values()
        for item in sequence(record["artifacts"])
        if mapping(item)["copy_path"] is not None
        and mapping(item)["format"] != "directory"
    }
    manifest_names = {"checkpoints/" + name + "/manifest.json" for name in checkpoints}
    for name in sorted(set(physical) - snapshot_names - manifest_names):
        append(name)
    prefix_open = True
    for checkpoint, record in checkpoints.items():
        start = len(artifacts)
        copies = [
            mapping(item)
            for item in sequence(record["artifacts"])
            if mapping(item)["copy_path"] is not None
            and mapping(item)["format"] != "directory"
        ]
        for item in copies:
            append(relative_path(item["copy_path"]))
        stop = len(artifacts)
        manifest = append("checkpoints/" + checkpoint + "/manifest.json")
        physical_bound = (
            manifest["exists"] is True
            and manifest["sha256"] == checkpoint_hashes[checkpoint]
            and record["sealed"] is True
            and record["validity"] == "valid"
            and (
                (
                    manifest["check"] == "clear"
                    and manifest["completeness"] == "complete"
                )
                or (
                    manifest["logical_class"] == "unverified_retained_original"
                    and manifest["format"] == "unparsed_original"
                    and manifest["check"] == "invalid"
                    and manifest["completeness"] == "incomplete"
                )
            )
            and all(
                relative_path(item["copy_path"]) in physical
                and mapping(physical[relative_path(item["copy_path"])])["sha256"]
                == item["copy_sha256"]
                and mapping(physical[relative_path(item["copy_path"])])["bytes"]
                == item["bytes"]
                for item in copies
            )
        )
        bound = (
            physical_bound
            and checkpoint in verified_ranges
            and manifest["check"] == "clear"
            and manifest["completeness"] == "complete"
        )
        prefix_open = prefix_open and physical_bound
        if prefix_open:
            ranges[checkpoint] = (start, stop)
        if checkpoint in key_checkpoints:
            present = [
                mapping(physical[relative_path(item["copy_path"])])
                for item in copies
                if relative_path(item["copy_path"]) in physical
            ]
            references[checkpoint] = (
                validate_b2u_manifest_ref if b2u else validate_b2_manifest_ref
            )(
                {
                    "checkpoint_id": checkpoint,
                    "path": "checkpoints/" + checkpoint + "/manifest.json",
                    "sha256": checkpoint_hashes[checkpoint],
                    "physical_count": len(present),
                    "physical_bytes": sum(integer(item["bytes"]) for item in present),
                    "sequence_start": start,
                    "sequence_end": stop,
                    "complete": bound
                    and record["sealed"] is True
                    and record["validity"] == "valid"
                    and all(
                        mapping(item)["completeness"] == "complete"
                        for item in artifacts[start:stop]
                    ),
                }
            )
    require(set(physical) <= consumed, "b2_retained_inventory_coverage")
    return artifacts, ranges, references, physical


def b2_case_result(
    case: str,
    checkpoints: dict[str, contract.Record],
    admissions: list[contract.JSON],
    manifest_refs: dict[str, contract.Record],
    *,
    namespace_started: bool,
    verified: bool,
    primary_safe_code: str | None = None,
    finalization_safe_code: str | None = None,
    final_scan_negative: bool = False,
    b2u: bool = False,
) -> contract.Record:
    """Project selected case evidence while retaining actual admission outcomes."""
    from contract import (
        B2_CASES,
        B2_COMMANDS,
        B2_HAZARD_CASES,
        B2_STAGES,
        B2U_CASES,
        B2U_COMMANDS,
        B2U_HAZARD_CASES,
        B2U_STAGES,
        CLIENT_COUNTERS,
        COMMAND_IDS,
        COUNTERS,
        JSON,
        Record,
        b2_admitted_exit,
        b2_count_evidence,
        b2_expected_counts,
        b2_expected_exit,
        b2_selector,
        b2u_selector,
        choice,
        counters,
        encode,
        integer,
        mapping,
        require,
        sequence,
        string,
        validate_b2_actual_exit,
        validate_b2_case_result,
        validate_b2_manifest_ref,
        validate_b2_stage_result,
        validate_b2u_case_result,
        validate_b2u_manifest_ref,
        validate_b2u_stage_result,
    )

    require(type(b2u) is bool, "b2_result_profile")
    choice(case, B2U_CASES if b2u else B2_CASES)
    selected_stages = B2U_STAGES if b2u else B2_STAGES[case]
    selector = (b2u_selector if b2u else b2_selector)(case)
    rows = tuple(
        row for row in (B2U_COMMANDS if b2u else B2_COMMANDS) if row.case_id == case
    )
    admitted: dict[str, Record] = {}
    for raw in admissions:
        entry = mapping(raw)
        if entry["case_id"] != case:
            continue
        checkpoint = string(entry["checkpoint_id"])
        require(checkpoint not in admitted, "b2_result_duplicate_admission")
        admitted[checkpoint] = entry
    outcomes: dict[str, Record] = {}
    for row in rows:
        outcome = (
            b2_admitted_exit(row.checkpoint, admitted[row.checkpoint]["actual_exit"])
            if row.checkpoint in admitted
            else b2_expected_exit(row, not_started=True)
        )
        validate_b2_actual_exit(
            outcome, incomplete=not verified and primary_safe_code is not None
        )
        require(
            outcome["command_id"] == row.checkpoint
            and (outcome["not_started"] is False) == (row.checkpoint in admitted),
            "b2_result_admission_outcome",
        )
        if row.checkpoint in checkpoints:
            commands = sequence(checkpoints[row.checkpoint]["commands"])
            require(
                len(commands) == 1 and mapping(commands[0])["actual"] == outcome,
                "b2_result_sealed_exit",
            )
        outcomes[row.checkpoint] = outcome
    require(set(admitted) <= set(outcomes), "b2_result_admission_scope")
    stages: list[JSON] = []
    hazard = case in (B2U_HAZARD_CASES if b2u else B2_HAZARD_CASES)
    active_stages = [
        stage
        for stage in selected_stages
        if any(row.stage == stage and row.checkpoint in admitted for row in rows)
        or stage == "B"
        and namespace_started
    ]
    for stage in selected_stages:
        identity = case + "_" + stage
        selected = tuple(row for row in rows if row.stage == stage)
        expected_ids = ([case + "0"] if stage == "B" else []) + [
            row.checkpoint for row in selected
        ]
        available = [name for name in expected_ids if name in checkpoints]
        require(
            available == expected_ids[: len(available)], "b2_result_checkpoint_prefix"
        )
        records = [checkpoints[name] for name in available]
        actual: list[JSON] = [outcomes[row.checkpoint] for row in selected]
        started = stage in active_stages or bool(records)
        provider_ran = any(
            outcomes[row.checkpoint]["not_started"] is False
            and (stage != "B" or row.command not in COMMAND_IDS[:3])
            for row in selected
        )
        settled_commands = all(
            outcomes[row.checkpoint]["not_started"] is True
            or row.checkpoint in checkpoints
            and checkpoints[row.checkpoint]["validity"] == "valid"
            and checkpoints[row.checkpoint]["sealed"] is True
            for row in selected
        )
        evidence_complete = (
            started
            and settled_commands
            and bool(records)
            and all(
                record["validity"] == "valid" and record["sealed"] is True
                for record in records
            )
            and all(
                name in manifest_refs and manifest_refs[name]["complete"] is True
                for name in available
            )
        )
        external_failure = (
            started
            and bool(active_stages)
            and stage == active_stages[-1]
            and (not verified or final_scan_negative)
        )
        stage_primary: JSON = next(
            (
                record["primary_safe_code"]
                for record in records
                if record["primary_safe_code"] is not None
            ),
            primary_safe_code if external_failure else None,
        )
        stage_finalization: JSON = next(
            (
                record["finalization_safe_code"]
                for record in records
                if record["finalization_safe_code"] is not None
            ),
            finalization_safe_code if external_failure else None,
        )
        operation_complete = (
            evidence_complete
            and available == expected_ids
            and all(record["operation_result"] == "expected" for record in records)
            and encode(actual) == encode([b2_expected_exit(row) for row in selected])
            and not external_failure
        )
        if external_failure and stage_primary is None and stage_finalization is None:
            stage_finalization = "b2_case_final_evidence_unverified"
        # Final scanning can fail after every command was already admitted,
        # completed and sealed. Preserve those exits without claiming that the
        # unverified snapshots are complete or inventing an unstarted suffix.
        completed_before_scan_failure = (
            not evidence_complete
            and finalization_safe_code is not None
            and available == expected_ids
            and settled_commands
            and all(record["operation_result"] == "expected" for record in records)
            and encode(actual) == encode([b2_expected_exit(row) for row in selected])
            and any(
                name in manifest_refs and manifest_refs[name]["complete"] is False
                for name in available
            )
            and stage_primary is None
        )
        if completed_before_scan_failure and stage_finalization is None:
            stage_finalization = finalization_safe_code
        if stage_finalization is not None:
            evidence_complete = False
        validity = (
            "not_started"
            if not started
            else "valid"
            if evidence_complete
            else "invalid"
        )
        counts: Record | None = None
        if evidence_complete:
            counts = counters(provider_ran)
            for field in COUNTERS:
                if field not in CLIENT_COUNTERS:
                    counts[field] = sum(
                        integer(mapping(record["counts"])[field]) for record in records
                    )
        counts_value, uncertainty = b2_count_evidence(
            counts, provider_ran, validity, identity
        )
        input_binding = records[0]["input_binding"] if records else None
        before = records[0]["starting_state"] if records else None
        after = records[-1]["ending_state"] if records else None
        if validity == "invalid":
            for field, value in (
                ("input_binding", input_binding),
                ("before_state", before),
                ("after_state", after),
            ):
                if value is None:
                    uncertainty.append(
                        {
                            "field": field,
                            "scope": identity,
                            "reason": "required_evidence_unavailable",
                        }
                    )
        references: list[JSON] = []
        for name in available:
            require(name in manifest_refs, "b2_result_manifest_ref_missing")
            references.append(
                (validate_b2u_manifest_ref if b2u else validate_b2_manifest_ref)(
                    manifest_refs[name]
                )
            )
        response_refs: list[JSON] = [
            mapping(response)["response_ref"]
            for record in records
            for response in sequence(record["response_observations"])
        ]
        finding_refs: list[JSON] = [
            reference
            for record in records
            for reference in sequence(record["finding_manifest_refs"])
        ]
        pending_control = case == "B2S" and stage == "B"
        known_negative = (
            b2u
            and started
            and (
                any(record["omission"] == "fail" for record in records)
                or external_failure
                and final_scan_negative
            )
        )
        value = {
            "case_id": case,
            "stage_id": stage,
            "classification": selector["classification"],
            "validity": validity,
            "operation_result": "expected"
            if operation_complete
            else "unexpected"
            if evidence_complete
            else "blocked",
            "omission": "fail"
            if known_negative
            or evidence_complete
            and (hazard or not operation_complete)
            else "pass"
            if operation_complete
            else "blocked",
            "admissibility": ("forbidden" if hazard else "blocked")
            if b2u and started and not operation_complete
            else "forbidden"
            if evidence_complete and (hazard or not operation_complete)
            else "candidate_admissible"
            if operation_complete
            else "blocked",
            "control_result": (
                "blocked"
                if not evidence_complete
                else "not_applicable"
                if not hazard
                else "fail"
                if not operation_complete
                else "blocked"
                if pending_control
                else "pass"
            ),
            "proof_result": (
                "not_started"
                if not started
                else "invalid"
                if not evidence_complete
                else "valid_fail"
                if not operation_complete
                else "normal_complete"
                if not hazard
                else "not_started"
                if pending_control
                else "hazard_control_complete"
            ),
            "expected_exits": [b2_expected_exit(row) for row in selected],
            "actual_exits": actual,
            "expected_counts": b2_expected_counts(
                2 if stage == "B" else 4 if b2u and stage == "U" else 1,
                2 if b2u and stage == "U" else int(stage == "B"),
            ),
            "observed_counts": counts_value,
            "uncertainties": uncertainty,
            "input_binding": input_binding,
            "before_state": before,
            "after_state": after,
            "response_refs": response_refs,
            "checkpoint_refs": references,
            "finding_refs": finding_refs,
            "artifact_completeness": "complete"
            if evidence_complete
            else "incomplete"
            if started
            else "not_started",
            "primary_safe_code": stage_primary,
            "finalization_safe_code": stage_finalization,
        }
        stages.append(
            (validate_b2u_stage_result if b2u else validate_b2_stage_result)(
                value, case, stage
            )
        )
    begun = [
        mapping(stage)
        for stage in stages
        if mapping(stage)["validity"] != "not_started"
    ]
    terminal = begun[-1] if begun else mapping(stages[0])
    provider_ran = any(
        outcomes[row.checkpoint]["not_started"] is False
        and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
        for row in rows
    )
    aggregate: Record | None = None
    if begun and all(stage["observed_counts"] is not None for stage in begun):
        aggregate = counters(provider_ran)
        for field in COUNTERS:
            if field not in CLIENT_COUNTERS:
                aggregate[field] = sum(
                    integer(mapping(stage["observed_counts"])[field]) for stage in begun
                )
    aggregate_value, uncertainty = b2_count_evidence(
        aggregate, provider_ran, string(terminal["validity"]), case
    )
    result: Record = {
        "case_id": case,
        "classification": selector["classification"],
        "stages": stages,
        **{
            field: terminal[field]
            for field in (
                "validity",
                "omission",
                "admissibility",
                "control_result",
                "proof_result",
                "artifact_completeness",
                "primary_safe_code",
                "finalization_safe_code",
            )
        },
        "expected_counts": b2_expected_counts(
            8 if b2u else len(selected_stages) + 1, 3 if b2u else 1
        ),
        "observed_counts": aggregate_value,
        "uncertainties": uncertainty,
    }
    if (
        b2u
        and result["validity"] == "invalid"
        and any(stage["omission"] == "fail" for stage in begun)
    ):
        result["omission"] = "fail"
    return (validate_b2u_case_result if b2u else validate_b2_case_result)(result, case)


def b2u_bound_generation(
    inputs: Path,
    checkpoint: str,
    binding: contract.Record,
    ca_certificate: str,
    canaries: dict[str, str],
    records: dict[str, contract.Record],
    manifest_hashes: contract.Record,
) -> bytes:
    """Independently reopen the selected generation and its N05 authority."""
    import stat

    from artifact_scan import verify_snapshot_copy
    from contract import (
        B2U_CHECKPOINT_CASES,
        B2U_SUITE_CONTRACT,
        b2u_epoch,
        encode,
        mapping,
        require,
        sha256,
        strict_json,
        validate_b2u_input_binding,
        validate_checkpoint,
    )
    from synthetic_api import b2u_configuration

    case = B2U_CHECKPOINT_CASES.get(checkpoint)
    require(case is not None, "b2u_parent_generation_checkpoint")
    assert case is not None
    epoch = b2u_epoch(checkpoint)
    binding = validate_b2u_input_binding(binding, case)
    require(binding["input_epoch"] == epoch, "b2u_parent_generation_epoch")
    originals: list[bytes] = []
    for number in range(epoch + 1):
        path = inputs / f"b2u-configuration-{number}.json"
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            require(
                stat.S_ISREG(before.st_mode)
                and before.st_nlink == 1
                and before.st_uid == os.getuid()
                and stat.S_IMODE(before.st_mode) == 0o600
                and 0 < before.st_size <= 65536,
                "b2u_parent_generation_identity",
            )
            raw = stream.read(65537)
            after = os.fstat(stream.fileno())
        require(
            len(raw) == before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns
            and before.st_ctime_ns == after.st_ctime_ns
            and os.path.samestat(after, path.lstat()),
            "b2u_parent_generation_changed",
        )
        expected = (
            encode(b2u_configuration(case, ca_certificate, canaries))
            if number == 0
            else b"null\n"
        )
        require(raw == expected, "b2u_parent_generation_value")
        originals.append(raw)
    require(
        binding["configuration_sha256"] == sha256(originals[epoch])
        and binding["previous_generation_sha256"]
        == (sha256(originals[0]) if epoch else None),
        "b2u_parent_generation_hash",
    )
    if epoch == 0:
        require(
            not os.path.lexists(inputs / "b2u-configuration-1.json"),
            "b2u_parent_generation_early",
        )
    else:
        predecessor = case + "_N_05"
        require(
            predecessor in records and predecessor in manifest_hashes,
            "b2u_parent_generation_unsealed",
        )
        record = records[predecessor]
        encoded = encode(record)
        path = inputs.parents[1] / "checkpoints" / predecessor / "manifest.json"
        verify_snapshot_copy(path, manifest_hashes[predecessor], len(encoded))
        original = validate_checkpoint(
            strict_json(path.read_bytes()), suite=B2U_SUITE_CONTRACT
        )
        require(
            original == record
            and original["case_id"] == case
            and original["source_hashes"] == binding["source_hashes"]
            and original["sealed"] is True
            and original["validity"] == "valid"
            and original["operation_result"] == "expected"
            and original["completion_state"] == "complete"
            and mapping(original["input_binding"])["configuration_sha256"]
            == sha256(originals[0]),
            "b2u_parent_generation_predecessor",
        )
    return originals[epoch]


def b2_verify_plan_admission(
    evidence: Path,
    source: Path,
    checkpoint: str,
    records: dict[str, contract.Record],
    manifest_hashes: contract.Record,
    previous_registry: contract.Record,
    source_hashes: contract.Record,
    scan_canaries: dict[str, str],
    *,
    b2u: bool = False,
) -> contract.Record:
    """Reopen sealed originals and bind the selected saved-plan admission."""
    from artifact_scan import (
        Scanner,
        b2_artifact_findings,
        b2_binary_plan_document,
        b2_bootstrap_plan_document,
        b2_live_state_binding,
        b2_read_plan_document,
        b2_schema_document,
        b2_state_document,
        b2_state_original,
        b2u_artifact_findings,
        b2u_binary_plan_document,
        b2u_bootstrap_plan_document,
        b2u_live_state_binding,
        b2u_read_plan_document,
        b2u_state_document,
        b2u_state_original,
        bind_saved_b2_apply,
        bind_saved_b2u_apply,
        registry_extends,
        verify_registry,
        verify_snapshot_copy,
    )
    from contract import (
        B2_COMMANDS,
        B2_FIXTURES,
        B2_STAGES,
        B2_SUITE_CONTRACT,
        B2U_COMMANDS,
        B2U_STAGES,
        B2U_SUITE_CONTRACT,
        Record,
        b2_command,
        b2u_command,
        digest,
        encode,
        integer,
        mapping,
        relative_path,
        require,
        sequence,
        sha256,
        source_inventory,
        strict_json,
        string,
        validate_b2_input_binding,
        validate_b2_service,
        validate_b2u_effect,
        validate_b2u_input_binding,
        validate_b2u_service,
        validate_checkpoint,
    )
    from isolation import input_role
    from synthetic_api import b2_configuration, b2_create_request, b2u_configuration

    require(type(b2u) is bool, "b2_parent_profile")
    selected_suite = B2U_SUITE_CONTRACT if b2u else B2_SUITE_CONTRACT
    commands = B2U_COMMANDS if b2u else B2_COMMANDS
    row = (b2u_command if b2u else b2_command)(checkpoint)
    require(row.command == "apply", "b2_parent_saved_apply_only")
    case, stage = row.case_id, row.stage
    stages = B2U_STAGES if b2u else B2_STAGES[case]
    require(
        source_inventory(source, selected_suite) == source_hashes,
        "b2_parent_source_changed",
    )
    inputs = evidence / case / "inputs"
    outputs = evidence / case / "outputs"
    input_name = "checkpoints/" + checkpoint + "/input-binding.json"
    binding_path = inputs / input_name
    size = binding_path.lstat().st_size
    require(0 < size <= 16777216, "b2_parent_input_size")
    binding_bytes = binding_path.read_bytes()
    verify_snapshot_copy(binding_path, sha256(binding_bytes), size)
    binding = (validate_b2u_input_binding if b2u else validate_b2_input_binding)(
        strict_json(binding_bytes), case
    )
    require(
        binding_bytes == encode(binding)
        and binding["source_hashes"] == source_hashes
        and binding["regular_inputs_manifest_sha256"]
        == sha256(encode(previous_registry)),
        "b2_parent_input_generation",
    )
    entries = list(sequence(previous_registry["entries"]))
    for name, kind, data in (
        ("checkpoints/" + checkpoint, "directory", None),
        (input_name, "file", binding_bytes),
    ):
        producer, classification = input_role(name, case)
        entries.append(
            {
                "path": name,
                "sha256": None if data is None else sha256(data),
                "type": kind,
                "bytes": 0 if data is None else len(data),
                "producer": producer,
                "checkpoint_id": checkpoint,
                "class": classification,
            }
        )
    current_registry: Record = {
        "schema": "b2u_input_registry_v1" if b2u else "b2_input_registry_v1",
        "entries": sorted(entries, key=lambda item: string(mapping(item)["path"])),
    }
    registry_extends(previous_registry, current_registry, b2=not b2u, b2u=b2u)
    verify_registry(inputs, current_registry, case, b2=not b2u, b2u=b2u)

    loaded: dict[str, Record] = {}

    def sealed(identity: str) -> Record:
        if identity in loaded:
            return loaded[identity]
        require(
            identity in records and identity in manifest_hashes,
            "b2_parent_unsealed_checkpoint",
        )
        record = records[identity]
        raw = encode(record)
        path = evidence / "checkpoints" / identity / "manifest.json"
        verify_snapshot_copy(path, digest(manifest_hashes[identity]), len(raw))
        original = validate_checkpoint(
            strict_json(path.read_bytes()), suite=selected_suite
        )
        require(
            original == record
            and original["case_id"] == case
            and original["source_hashes"] == source_hashes
            and original["sealed"] is True
            and original["validity"] == "valid"
            and original["operation_result"] == "expected"
            and original["completion_state"] == "complete",
            "b2_parent_checkpoint_not_usable",
        )
        loaded[identity] = original
        return original

    def saved(identity: str, name: str, *, live: bool = False) -> bytes:
        original_ref = case + "/outputs/" + relative_path(name)
        matches = [
            mapping(item)
            for item in sequence(sealed(identity)["artifacts"])
            if mapping(item)["original_path"] == original_ref
        ]
        require(len(matches) == 1, "b2_parent_artifact_binding")
        artifact = matches[0]
        copy_ref = "checkpoints/" + identity + "/outputs/" + name
        require(
            artifact["exists"] is True
            and artifact["completeness"] == "complete"
            and artifact["check"] in ("clear", "match")
            and artifact["copy_path"] == copy_ref
            and artifact["copy_sha256"] == artifact["sha256"]
            and artifact["mirror_target"] is None
            and artifact["mirror_target_sha256"] is None,
            "b2_parent_artifact_unusable",
        )
        path = evidence / copy_ref
        verify_snapshot_copy(path, artifact["sha256"], artifact["bytes"])
        if live:
            verify_snapshot_copy(
                evidence / original_ref, artifact["sha256"], artifact["bytes"]
            )
        return path.read_bytes()

    def command_id(selected_stage: str, command: str) -> str:
        return next(
            item.checkpoint
            for item in commands
            if item.case_id == case
            and item.stage == selected_stage
            and item.command == command
        )

    plan_checkpoint = command_id(stage, "plan")
    show_checkpoint = command_id(stage, "show_plan")
    show_manifest = sealed(show_checkpoint)
    body = mapping(
        strict_json(
            saved(show_checkpoint, "b2/" + show_checkpoint + ".json", live=True)
        )
    )
    require(
        body["checkpoint_id"] == show_checkpoint
        and body["registry"] == previous_registry
        and body["input_binding"] == show_manifest["input_binding"]
        and body["ending_state"] == show_manifest["ending_state"]
        and body["service_after"] == show_manifest["service_after"],
        "b2_parent_show_boundary",
    )
    plan = mapping(strict_json(encode(mapping(body["plans"])[stage])))
    for source_name, binding_key in zip(B2_FIXTURES, ("fixture_sha256", "lock_sha256")):
        fixture_bytes = saved(
            show_checkpoint, "work/" + Path(source_name).name, live=True
        )
        require(
            sha256(fixture_bytes) == binding[binding_key] == source_hashes[source_name],
            "b2_parent_fixture_original",
        )
    saved(plan_checkpoint, "work/" + row.arguments[-1], live=True)
    saved(show_checkpoint, "work/" + row.arguments[-1], live=True)
    canaries = {
        name: string(value)
        for name, value in mapping(
            strict_json((inputs / "synthetic-inputs.json").read_bytes())
        ).items()
    }
    require(
        all(scan_canaries.get(name) == value for name, value in canaries.items()),
        "b2_parent_scan_channel_binding",
    )
    certificate = (inputs / "server.pem").read_text("ascii")
    ca_certificate = (inputs / "ca.pem").read_text("ascii")
    configuration = (b2u_configuration if b2u else b2_configuration)(
        case, ca_certificate, canaries
    )
    if b2u:
        configuration_bytes = b2u_bound_generation(
            inputs,
            checkpoint,
            binding,
            ca_certificate,
            canaries,
            records,
            manifest_hashes,
        )
    else:
        configuration_bytes = (inputs / "b2-configuration.json").read_bytes()
        require(
            configuration_bytes == encode(configuration)
            and sha256(configuration_bytes) == binding["configuration_sha256"],
            "b2_parent_configuration_original",
        )
    endpoint = mapping(strict_json((inputs / "endpoint.json").read_bytes()))
    require(
        endpoint["ip"] == "127.0.0.1" and 0 < integer(endpoint["port"]) <= 65535,
        "b2_parent_endpoint",
    )
    domain = "127.0.0.1:" + str(endpoint["port"])
    service = (validate_b2u_service if b2u else validate_b2_service)(
        show_manifest["service_after"]
    )
    if service["exists"]:
        effect = b2_create_request(configuration)
        effect.update(
            {"client_id": "gmi-synthetic-client", "client_secret": canaries["G"]}
        )
        if b2u:
            previous_receipt: str | None = None
            previous_domain: str | None = None
            for number in range(1, integer(service["revision"]) + 1):
                path = inputs / f"effect-{number}.json"
                size = path.lstat().st_size
                require(0 < size <= 16777216, "b2u_parent_effect_size")
                actual = path.read_bytes()
                verify_snapshot_copy(path, sha256(actual), size)
                receipt = validate_b2u_effect(strict_json(actual))
                if number == 2:
                    effect = {**effect, "encryption_key": None}
                require(
                    actual == encode(receipt)
                    and receipt["case_id"] == case
                    and receipt["revision"] == number
                    and receipt["previous_effect_sha256"] == previous_receipt
                    and receipt["before_sha256"] == previous_domain
                    and receipt["after"] == effect,
                    "b2u_parent_effect_chain",
                )
                previous_receipt = sha256(actual)
                previous_domain = sha256(encode(effect))
            require(
                previous_domain == service["state_sha256"], "b2u_parent_service_head"
            )
        else:
            actual = (inputs / "effect-1.json").read_bytes()
            require(
                encode(strict_json(actual)) == encode(effect)
                and sha256(encode(effect)) == service["state_sha256"],
                "b2_parent_service_original",
            )
    previous_stage = None if stage == "B" else stages[stages.index(stage) - 1]
    state = (b2u_live_state_binding if b2u else b2_live_state_binding)(
        outputs, case, show_checkpoint, previous_stage, service
    )
    require(state == show_manifest["ending_state"], "b2_parent_current_state")
    schema = b2_schema_document(
        strict_json(
            saved(command_id("B", "schema"), "capture/B/schema.stdout", live=True)
        )
    )
    show_bytes = saved(
        show_checkpoint, "capture/" + stage + "/show_plan.stdout", live=True
    )
    show = mapping(strict_json(show_bytes))
    previous: bytes | None = None
    if previous_stage is None:
        (b2u_bootstrap_plan_document if b2u else b2_bootstrap_plan_document)(
            show, case, ca_certificate, canaries, domain, schema
        )
    else:
        baseline = (b2u_state_original if b2u else b2_state_original)(
            saved(command_id("B", "apply"), "work/terraform.tfstate"),
            case,
            "B",
            certificate,
            ca_certificate,
            canaries,
            None,
        )
        baseline_instance = mapping(
            sequence(mapping(sequence(baseline["resources"])[0])["instances"])[0]
        )
        attributes = mapping(baseline_instance["attributes"])
        previous = saved(show_checkpoint, "work/terraform.tfstate", live=True)
        (b2u_state_original if b2u else b2_state_original)(
            previous,
            case,
            previous_stage,
            certificate,
            ca_certificate,
            canaries,
            baseline,
        )
        previous_resource = (b2u_state_document if b2u else b2_state_document)(
            strict_json(
                saved(
                    command_id(previous_stage, "show_state"),
                    "capture/" + previous_stage + "/show_state.stdout",
                    live=True,
                )
            ),
            case,
            previous_stage,
            certificate,
            ca_certificate,
            canaries,
            attributes,
        )
        (b2u_read_plan_document if b2u else b2_read_plan_document)(
            show,
            case,
            stage,
            certificate,
            ca_certificate,
            canaries,
            previous_resource,
            attributes,
            domain,
        )
    scanner = Scanner(scan_canaries, collect_locations=True, collect_spans=b2u)
    plan_path = outputs / "work" / row.arguments[-1]
    metadata = scanner.artifact(plan_path)
    (b2u_binary_plan_document if b2u else b2_binary_plan_document)(
        scanner,
        case,
        stage,
        show,
        schema,
        (source / B2_FIXTURES[0]).read_bytes(),
        (source / B2_FIXTURES[1]).read_bytes(),
        previous,
    )
    findings = (b2u_artifact_findings if b2u else b2_artifact_findings)(
        evidence,
        scanner,
        show_checkpoint,
        str(plan_path.relative_to(evidence)),
        metadata,
        certificate,
    )
    require(
        all(mapping(finding)["expected"] is True for finding in findings),
        "b2_parent_unexpected_plan_finding",
    )
    seals = {
        "checkpoints/" + identity + "/manifest.json": digest(manifest_hashes[identity])
        for identity in (plan_checkpoint, show_checkpoint)
    }
    return (bind_saved_b2u_apply if b2u else bind_saved_b2_apply)(
        plan_path,
        plan,
        binding,
        state,
        service,
        checkpoint,
        seals,
    )


def main() -> int:
    # Keep all engine admissions in this sole public runner.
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
        reference,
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
    from contract import (
        B2_CASES,
        B2_CHECKPOINT_IDS,
        B2_COMMANDS,
        B2U_CASES,
        B2U_CHECKPOINT_CASES,
        B2U_CHECKPOINT_IDS,
        B2U_COMMANDS,
        b2_command,
        b2u_command,
    )

    key_cases = B2U_CASES if suite.b2u else B2_CASES
    key_commands = B2U_COMMANDS if suite.b2u else B2_COMMANDS
    key_checkpoints = B2U_CHECKPOINT_IDS if suite.b2u else B2_CHECKPOINT_IDS
    key_command = b2u_command if suite.b2u else b2_command
    key_prefix = "b2u" if suite.b2u else "b2"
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

    def write_custody() -> None:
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

    if not suite.key_material:
        write_custody()
    suite_started = time.monotonic()
    results: dict[str, Record] = {}
    created_names: list[str] = []
    verified_names: set[str] = set()
    stopped_at = "initial"
    record_hashes: Record = {"run_sha256": None, "summary_sha256": None}
    lifetime_records: list[JSON] = []
    all_artifacts: list[JSON] = []
    final_artifact_records: dict[str, Record] = {}
    failed_scan_occurrences: dict[str, list[Record]] = {}
    late_scan_findings: list[JSON] = []
    snapshot_ranges: dict[str, tuple[int, int]] = {}
    owned = cast(list[OwnedNamespace], [])
    checkpoint_records: dict[str, Record] = {}
    checkpoint_hashes: Record = {}
    sealed_registry: Record | None = None
    stage_copy_bytes: dict[str, int] = {}
    stage_scan_seconds: dict[str, float] = {}
    known_leaks: set[str] = set()
    c5_started: float | None = None
    b2_started: float | None = None
    b2_manifest_refs: dict[str, Record] = {}
    b2_final_negative_cases: set[str] = set()
    b2_primary_safe_code: str | None = None
    b2_finalization_safe_code: str | None = None
    b2_settlement_started = False
    b2_custody_complete = False
    b2_admitted_plans: dict[str, Record] = {}

    def seal_lifecycle(instance: OwnedNamespace, delivered: list[JSON]) -> None:
        from artifact_scan import (
            copy_checkpoint_outputs,
            registry_extends,
            state_binding,
            verify_registry,
        )
        from contract import (
            B2_FIXTURES,
            B2_WINDOWS,
            B2U_WINDOWS,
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
        is_c5 = (suite.c5 and case in C5_CASES) or (
            suite.key_material and case == "C5C"
        )
        is_b2 = suite.key_material and case in key_cases
        is_b2u = is_b2 and suite.b2u
        require(
            suite.lifecycle and (case == "LC" or is_c5 or is_b2),
            "checkpoint_owner",
        )
        ordered = suite.checkpoint_ids
        require(len(checkpoint_records) < len(ordered), "checkpoint_exhausted")
        checkpoint = ordered[len(checkpoint_records)]
        if is_b2u:
            CHECKPOINT_IDS = tuple(
                item for item in key_checkpoints if B2U_CHECKPOINT_CASES[item] == case
            )
        elif is_c5 or is_b2:
            CHECKPOINT_IDS = tuple(item for item in ordered if item.startswith(case))
        require(checkpoint in CHECKPOINT_IDS, "checkpoint_case_order")
        initial = checkpoint == (case + "0" if is_c5 or is_b2 else "LC0")
        row = (
            None
            if initial
            else key_command(checkpoint)
            if is_b2
            else c5_command(checkpoint)
            if is_c5
            else lifecycle_command(checkpoint)
        )
        stage_id = ("B" if is_c5 or is_b2 else "LC1") if row is None else row.stage
        stage = case + "_" + stage_id if is_c5 or is_b2 else stage_id
        if initial:
            sealed_registry = None
        outputs = instance.evidence / "outputs"
        inputs = instance.evidence / "inputs"
        folder = "b2" if is_b2 else "c5" if is_c5 else "lifecycle"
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
                (
                    "response_observations",
                    "operation_result",
                    "completion_state",
                    "evidence_validity",
                    "primary_safe_code",
                )
                if is_b2
                else ("response_observations", "operation_result", "completion_state")
                if is_c5
                else ()
            ),
        )
        require(body["checkpoint_id"] == checkpoint, "checkpoint_boundary_order")
        if is_b2 and row is not None:
            for admitted_checkpoint, admitted_plan in b2_admitted_plans.items():
                admitted_row = key_command(admitted_checkpoint)
                if admitted_row.case_id == case:
                    require(
                        mapping(body["plans"]).get(admitted_row.stage) == admitted_plan,
                        "b2_parent_consumed_plan_changed",
                    )
            if row.command == "apply":
                require(checkpoint in b2_admitted_plans, "b2_parent_apply_not_admitted")
        provider_ran = CHECKPOINT_IDS.index(checkpoint) >= CHECKPOINT_IDS.index(
            case + "_B_04"
            if is_b2
            else case + "_B_validate"
            if is_c5
            else "LC1_validate"
        )
        require(body["provider_ran"] is provider_ran, "checkpoint_provider_scope")
        previous_registry = mapping(body["previous_registry"])
        current_registry = verify_registry(
            inputs, body["registry"], case, c5=suite.c5, b2=suite.b2, b2u=suite.b2u
        )
        registry_extends(
            previous_registry, current_registry, c5=suite.c5, b2=suite.b2, b2u=suite.b2u
        )
        require(
            sealed_registry is None or previous_registry == sealed_registry,
            "checkpoint_registry_chain",
        )
        binding = mapping(body["input_binding"])
        require(
            binding["regular_inputs_manifest_sha256" if is_b2 else "registry_sha256"]
            == sha256(encode(previous_registry)),
            "checkpoint_input_generation",
        )
        if is_b2:
            from contract import validate_b2_input_binding, validate_b2u_input_binding
            from synthetic_api import b2_configuration

            (validate_b2u_input_binding if is_b2u else validate_b2_input_binding)(
                binding, case
            )
            local_canaries = {
                key: string(value)
                for key, value in mapping(
                    strict_json((inputs / "synthetic-inputs.json").read_bytes())
                ).items()
            }
            if is_b2u:
                configuration_original = b2u_bound_generation(
                    inputs,
                    checkpoint,
                    binding,
                    (inputs / "ca.pem").read_text("ascii"),
                    local_canaries,
                    checkpoint_records,
                    checkpoint_hashes,
                )
            else:
                configuration_original = (inputs / "b2-configuration.json").read_bytes()
                require(
                    configuration_original
                    == encode(
                        b2_configuration(
                            case,
                            (inputs / "ca.pem").read_text("ascii"),
                            local_canaries,
                        )
                    ),
                    "b2_checkpoint_input_originals",
                )
            require(
                binding["configuration_sha256"] == sha256(configuration_original)
                and binding["source_hashes"] == hashes
                and binding["fixture_sha256"]
                == sha256((outputs / "work/main.tf").read_bytes())
                and binding["lock_sha256"]
                == sha256((outputs / "work/.terraform.lock.hcl").read_bytes()),
                "b2_checkpoint_input_originals",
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
            case + "_B_08" if is_b2 else case + "_B_apply" if is_c5 else "LC1_apply"
        )
        ending_state: Record | None
        if is_b2:
            from artifact_scan import b2_live_state_binding, b2u_live_state_binding
            from contract import validate_b2_service, validate_b2u_service

            applied = [
                item
                for item in key_commands
                if item.case_id == case
                and item.command == "apply"
                and CHECKPOINT_IDS.index(item.checkpoint)
                <= CHECKPOINT_IDS.index(checkpoint)
            ]
            try:
                if is_b2u:
                    ending_state = b2u_live_state_binding(
                        outputs,
                        case,
                        checkpoint,
                        applied[-1].stage if applied else None,
                        validate_b2u_service(body["service_after"]),
                        incomplete=body["operation_result"] != "expected"
                        or body["evidence_validity"] == "invalid",
                    )
                else:
                    ending_state = b2_live_state_binding(
                        outputs,
                        case,
                        checkpoint,
                        applied[-1].stage if applied else None,
                        validate_b2_service(body["service_after"]),
                    )
            except (Invalid, OSError, ValueError):
                if body["evidence_validity"] != "invalid":
                    raise
                ending_state = None
        else:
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
        service = (
            (validate_b2u_service if is_b2u else validate_b2_service)(
                body["service_after"]
            )
            if is_b2
            else validate_service_binding(body["service_after"])
        )
        previous_effect_hash: str | None = None
        previous_domain_hash: str | None = None
        for revision in range(1, integer(service["revision"]) + 1):
            canonical = mapping(
                strict_json((inputs / f"effect-{revision}.json").read_bytes())
            )
            canaries = mapping(
                strict_json((inputs / "synthetic-inputs.json").read_bytes())
            )
            if is_b2:
                from synthetic_api import b2_create_request

                if is_b2u:
                    from contract import validate_b2u_effect
                    from synthetic_api import b2u_configuration

                    receipt = validate_b2u_effect(canonical)
                    receipt_bytes = (inputs / f"effect-{revision}.json").read_bytes()
                    require(
                        receipt_bytes == encode(receipt)
                        and receipt["case_id"] == case
                        and receipt["revision"] == revision
                        and receipt["previous_effect_sha256"] == previous_effect_hash
                        and receipt["before_sha256"] == previous_domain_hash,
                        "b2u_checkpoint_effect_chain",
                    )
                    previous_effect_hash = sha256(receipt_bytes)
                    canonical = mapping(receipt["after"])
                    previous_domain_hash = sha256(encode(canonical))
                    selected_configuration: JSON = b2u_configuration(
                        case,
                        (inputs / "ca.pem").read_text("ascii"),
                        local_canaries,
                    )
                else:
                    selected_configuration = strict_json(configuration_original)
                # Compare the receipt domain with the source-bound CREATE shape.
                expected_state = b2_create_request(
                    None
                    if selected_configuration is None
                    else mapping(selected_configuration)
                )
                expected_state.update(
                    {
                        "client_id": "gmi-synthetic-client",
                        "client_secret": canaries["G"],
                    }
                )
                if is_b2u and revision >= 2:
                    expected_state["encryption_key"] = None
            else:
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
        expected_window = (
            B2U_WINDOWS
            if is_b2u
            else B2_WINDOWS
            if is_b2
            else C5_WINDOWS
            if is_c5
            else LIFECYCLE_WINDOWS
        ).get(checkpoint, ())
        responses: list[JSON] = []
        operation_failed = (
            body["operation_result"] == "unexpected"
            if is_b2u
            else body["operation_result"] != "expected"
            if is_b2
            else is_c5 and body["operation_result"] != "pass"
        )
        incomplete_response = (
            operation_failed or is_b2u and body["evidence_validity"] == "invalid"
        )
        if (is_c5 or is_b2) and row is not None:
            from artifact_scan import (
                verify_b2_responses,
                verify_b2u_responses,
                verify_c5_responses,
            )

            response_verifier = (
                verify_b2u_responses
                if is_b2u
                else verify_b2_responses
                if is_b2
                else verify_c5_responses
            )
            responses = response_verifier(
                inputs,
                checkpoint,
                sequence(body["response_observations"]),
                {
                    key: string(value)
                    for key, value in mapping(
                        strict_json((inputs / "synthetic-inputs.json").read_bytes())
                    ).items()
                },
                complete=not incomplete_response,
            )
        observed_window = (
            expected_window[: len(responses)]
            if incomplete_response
            else expected_window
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
                step
                in (
                    ("CREATE", "NULLABLE", "TYPED")
                    if is_b2u
                    else ("CREATE", "METHOD", "SECRET1", "SECRET2")
                )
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
            if is_c5 or is_b2:
                require(
                    encode(mapping(sequence(body["commands"])[0])["actual"])
                    == encode(actual_exit),
                    "b2_actual_exit_original" if is_b2 else "c5_actual_exit_original",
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
                case + "-initial-registry.json"
                if is_c5 or is_b2
                else "initial-registry.json"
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
        scan_canaries = dict(canary_values)
        if is_b2:
            for previous_case in sorted(
                name for name in verified_names if name in created_names
            ):
                previous_channels = mapping(
                    strict_json(
                        (
                            evidence / previous_case / "inputs/synthetic-inputs.json"
                        ).read_bytes()
                    )
                )
                for channel, marker in previous_channels.items():
                    scan_canaries[previous_case + "_" + channel] = string(marker)
        scanner = Scanner(scan_canaries, collect_locations=is_b2, collect_spans=is_b2u)
        checkpoint_findings: list[JSON] = []
        checkpoint_copy_failures: list[str] = []
        checkpoint_input_originals: set[str] = set()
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
            b2_case=case if is_b2 else None,
            b2_certificate=(inputs / "server.pem").read_text("ascii")
            if is_b2
            else None,
            b2_findings=checkpoint_findings if is_b2 else None,
            b2_failures=checkpoint_copy_failures if is_b2 else None,
            b2u=is_b2u,
        )
        if is_b2u and not initial:
            from artifact_scan import b2u_scan_input_originals

            checkpoint_input_originals = b2u_scan_input_originals(
                evidence,
                checkpoint,
                current_registry,
                scan_canaries,
                (inputs / "server.pem").read_text("ascii"),
                checkpoint_findings,
                checkpoint_copy_failures,
            )
        stage_scan_seconds[stage] = (
            stage_scan_seconds.get(stage, 0.0) + time.monotonic() - scan_started
        )
        stage_copy_bytes[stage] = stage_copy_bytes.get(stage, 0) + copied_bytes
        elapsed_scan = (
            sum(
                seconds
                for name, seconds in stage_scan_seconds.items()
                if name.startswith(case + "_")
            )
            if is_b2
            else stage_scan_seconds[stage]
        )
        require(elapsed_scan <= 120, "checkpoint_cumulative_scan_deadline")
        live_bytes = sum(
            path.stat().st_size
            for path in outputs.rglob("*")
            if path.is_file() and not path.is_symlink()
        )
        require(
            stage_copy_bytes[stage] + live_bytes <= 134217728,
            "checkpoint_stage_retention_limit",
        )
        b2_primary: JSON = None
        b2_finalization: JSON = None
        b2_invalid = False
        if is_b2:
            from artifact_scan import (
                b2_require_hazard_evidence,
                b2u_require_hazard_evidence,
            )
            from contract import choice, reference

            choice(body["evidence_validity"], ("valid", "invalid"))
            b2_primary = body["primary_safe_code"]
            if b2_primary is not None:
                reference(b2_primary)
            b2_invalid = body["evidence_validity"] == "invalid" or incomplete_binding
            for failure_code in checkpoint_copy_failures:
                if failure_code in (
                    "b2_snapshot_path_match",
                    "b2_unexpected_recovery_artifact",
                ):
                    operation_failed = True
                    if b2_primary is None:
                        b2_primary = failure_code
                else:
                    b2_invalid = True
                    if b2_finalization is None:
                        b2_finalization = failure_code
            checkpoint_negative = {
                string(mapping(finding)["channel"])
                for finding in checkpoint_findings
                if mapping(finding)["expected"] is False
            }
            known_leaks.update(checkpoint_negative)
            if is_b2u and checkpoint_negative:
                operation_failed = True
                if b2_primary is None:
                    b2_primary = "b2u_unexpected_output_secret"
            if not initial and not b2_invalid:
                try:
                    (
                        b2u_require_hazard_evidence
                        if is_b2u
                        else b2_require_hazard_evidence
                    )(
                        checkpoint,
                        checkpoint_findings,
                        {
                            string(mapping(artifact)["original_path"])
                            for artifact in artifacts
                            if mapping(artifact)["exists"] is True
                            and mapping(artifact)["completeness"] == "complete"
                            and mapping(artifact)["format"] != "directory"
                        }
                        | checkpoint_input_originals,
                    )
                except Failure as hazard_failure:
                    operation_failed = True
                    if b2_primary is None:
                        b2_primary = str(hazard_failure)
                except Invalid as hazard_invalid:
                    b2_invalid = True
                    if b2_finalization is None:
                        b2_finalization = str(hazard_invalid)
            if b2_invalid and b2_primary is None and b2_finalization is None:
                b2_finalization = "b2_checkpoint_evidence_unavailable"
        else:
            known_leaks.update(scanner.matches)
        manifest_value: Record = {
            "schema": "b2u_checkpoint_v1"
            if is_b2u
            else "b2_checkpoint_v1"
            if is_b2
            else C5_CHECKPOINT_SCHEMA
            if is_c5
            else CHECKPOINT_SCHEMA,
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
        if is_b2:
            from contract import (
                B2_HAZARD_CASES,
                B2U_HAZARD_CASES,
                b2_count_evidence,
                b2_selector,
                b2u_selector,
            )

            validity = "invalid" if b2_invalid else "valid"
            checkpoint_counts, checkpoint_uncertainties = b2_count_evidence(
                values,
                provider_ran,
                validity,
                checkpoint,
            )
            if ending_state is None:
                checkpoint_uncertainties.append(
                    {
                        "field": "ending_state",
                        "scope": checkpoint,
                        "reason": "required_evidence_unavailable",
                    }
                )
            if not artifacts or any(
                mapping(artifact)["completeness"] == "incomplete"
                for artifact in artifacts
            ):
                checkpoint_uncertainties.append(
                    {
                        "field": "artifacts",
                        "scope": checkpoint,
                        "reason": "required_evidence_unavailable",
                    }
                )
            hazard = case in (B2U_HAZARD_CASES if is_b2u else B2_HAZARD_CASES)
            injected = hazard and CHECKPOINT_IDS.index(
                checkpoint
            ) >= CHECKPOINT_IDS.index(
                case + "_B_06"
                if is_b2u
                else "B2S_N_01"
                if case == "B2S"
                else "B2H_B_06"
            )
            manifest_value.update(
                {
                    "fixture_hashes": {name: hashes[name] for name in B2_FIXTURES},
                    "stage_id": "initial" if initial else stage_id,
                    "b2_selector": (b2u_selector if is_b2u else b2_selector)(case),
                    "response_observations": responses,
                    "validity": validity,
                    "operation_result": (
                        "unexpected"
                        if is_b2u and operation_failed
                        else "blocked"
                        if b2_invalid
                        else "unexpected"
                        if operation_failed
                        else "expected"
                    ),
                    "omission": "fail"
                    if is_b2u and (hazard or operation_failed)
                    else "blocked"
                    if b2_invalid
                    else "fail"
                    if hazard or operation_failed
                    else "pass",
                    "admissibility": (
                        "forbidden"
                        if is_b2u and hazard
                        else "blocked"
                        if b2_invalid or (is_b2u and operation_failed)
                        else "forbidden"
                        if hazard or operation_failed
                        else "candidate_admissible"
                    ),
                    "control_result": (
                        "blocked"
                        if b2_invalid
                        else "not_applicable"
                        if not hazard
                        else "fail"
                        if operation_failed
                        else "pass"
                        if injected
                        else "blocked"
                    ),
                    "proof_result": (
                        "invalid"
                        if b2_invalid
                        else "valid_fail"
                        if operation_failed
                        else "normal_complete"
                        if not hazard
                        else "hazard_control_complete"
                        if injected
                        else "not_started"
                    ),
                    "completion_state": "stopped"
                    if b2_invalid or operation_failed
                    else "complete",
                    "sealed": not b2_invalid,
                    "counts": checkpoint_counts,
                    "uncertainty": checkpoint_uncertainties,
                    "finding_manifest_refs": []
                    if initial
                    else ["checkpoints/" + checkpoint + "/findings.json"],
                    "primary_safe_code": b2_primary,
                    "finalization_safe_code": b2_finalization,
                }
            )
        manifest = validate_checkpoint(manifest_value, suite=suite)
        raw_manifest = encode(manifest)
        write_private(destination / "manifest.json", raw_manifest)
        if is_b2 and not initial:
            from contract import (
                validate_b2_finding_manifest,
                validate_b2u_finding_manifest,
            )

            finding_manifest = (
                validate_b2u_finding_manifest
                if is_b2u
                else validate_b2_finding_manifest
            )(
                {
                    "schema": "b2u_findings_v1" if is_b2u else "b2_findings_v1",
                    "case_id": case,
                    "checkpoint_id": checkpoint,
                    "source_hashes": hashes,
                    "originals_manifest_ref": "checkpoints/"
                    + checkpoint
                    + "/manifest.json",
                    "originals_manifest_sha256": sha256(raw_manifest),
                    "findings": checkpoint_findings,
                    "complete": not b2_invalid,
                }
            )
            finding_bytes = encode(finding_manifest)
            write_private(destination / "findings.json", finding_bytes)
            require(
                (destination / "findings.json").read_bytes() == finding_bytes,
                "b2_finding_manifest_readback",
            )
        sync_directory(destination)
        sync_directory(root)
        require(
            (destination / "manifest.json").read_bytes() == raw_manifest
            and verify_registry(
                inputs, current_registry, case, c5=suite.c5, b2=suite.b2, b2u=suite.b2u
            )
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
                <= (1207959552 if suite.b2u else 1610612736),
                "c5_suite_retention_limit",
            )
        if is_b2:
            retained_b2 = 0
            for selected_case in key_cases:
                selected_roots = [
                    evidence / selected_case,
                    *(
                        child
                        for child in root.iterdir()
                        if child.is_dir() and child.name.startswith(selected_case)
                    ),
                ]
                selected_size = sum(
                    path.stat().st_size
                    for retained in selected_roots
                    if retained.exists()
                    for path in retained.rglob("*")
                    if path.is_file() and not path.is_symlink()
                )
                registry_path = root / (selected_case + "-initial-registry.json")
                if registry_path.exists():
                    selected_size += registry_path.stat().st_size
                require(selected_size <= 134217728, "b2_case_retention_limit")
                retained_b2 += selected_size
            require(
                retained_b2 <= (268435456 if is_b2u else 671088640),
                "b2_group_retention_limit",
            )
            require(
                sum(
                    path.stat().st_size
                    for path in evidence.rglob("*")
                    if path.is_file() and not path.is_symlink()
                )
                <= (1207959552 if is_b2u else 1610612736),
                "b2_suite_retention_limit",
            )
        manifest_hash = digest(sha256(raw_manifest))
        budget.seal_checkpoint(
            checkpoint,
            manifest_hash,
            values,
            sha256(encode(current_registry)),
            actual_exit=actual_exit if (is_c5 or is_b2) and row is not None else None,
        )
        checkpoint_records[checkpoint] = manifest
        checkpoint_hashes[checkpoint] = manifest_hash
        sealed_registry = current_registry
        disposition = (
            ("blocked" if b2_invalid or operation_failed else "sealed")
            if is_b2
            else "blocked"
            if scanner.matches or operation_failed
            else "sealed"
        )
        response: Record = {
            disposition: checkpoint,
            "manifest_sha256": manifest_hash,
            "registry_sha256": sha256(encode(current_registry)),
        }
        if is_b2:
            response.update(
                {
                    "validity": "invalid" if b2_invalid else "valid",
                    "primary_safe_code": b2_primary,
                }
            )
        instance.send(response)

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
            validate_b2_finding_manifest,
            validate_b2_manifest_ref,
            validate_checkpoint,
        )

        nonlocal final_scan_started, canonical_complete
        stopped_json_captures: set[Path] = set()
        stopped_json_failures: dict[str, str] = {}
        if stopped and suite.key_material:
            require(budget.current is not None, "b2_stopped_scan_admission")
            assert budget.current is not None
            pending = sequence(budget.current["checkpoint_admissions"])
            for index, raw_admission in enumerate(pending):
                admission = mapping(raw_admission)
                if (
                    admission["case_id"] not in key_cases
                    or admission["actual_exit"] is not None
                ):
                    continue
                row = key_command(string(admission["checkpoint_id"]))
                require(
                    index == len(pending) - 1 and row.case_id == admission["case_id"],
                    "b2_stopped_scan_pending_prefix",
                )
                if row.command in (
                    "version",
                    "schema",
                    "show_plan",
                    "show_state",
                    "output",
                ):
                    stopped_json_captures.add(
                        (
                            evidence
                            / row.case_id
                            / "outputs/capture"
                            / row.stage
                            / (row.command + ".stdout")
                        ).absolute()
                    )
        require(suite.lifecycle and not owned, "canonical_scan_before_reap")
        require(
            not stopped or suite.c5 or suite.key_material, "canonical_failure_profile"
        )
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
            + (
                C5_CASES
                if suite.c5
                else ("C5C", *key_cases)
                if suite.key_material
                else ()
            )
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
            if suite.c5 or suite.key_material:
                require(
                    case_scan_started - final_scan_started <= 120,
                    "c5_canonical_deadline",
                )
            root = evidence / name
            result = mapping(strict_json((root / "result.json").read_bytes()))
            case = string(result["case_id"])
            registry = verify_registry(
                root / "inputs",
                result["input_registry"],
                case,
                c5=suite.c5,
                b2=suite.b2,
                b2u=suite.b2u,
            )
            final_registries[name] = registry
            scan_canaries = dict(suite_canaries)
            if case == "Q3":
                scan_canaries.update(
                    {key: case_canaries[name][key] for key in ("old", "new")}
                )
            is_b2_case = suite.key_material and case in key_cases
            scanner = Scanner(
                scan_canaries,
                collect_locations=is_b2_case,
                collect_spans=suite.b2u and is_b2_case,
                retained_artifacts=final_artifact_records
                if suite.key_material
                else None,
                retained_failed_occurrences=failed_scan_occurrences
                if is_b2_case
                else None,
                retained_b2_findings=late_scan_findings if is_b2_case else None,
                stopped_json_captures=stopped_json_captures,
                stopped_json_failures=stopped_json_failures,
            )
            case_checkpoints = [
                item
                for item in checkpoints
                if (
                    B2U_CHECKPOINT_CASES.get(item) == case
                    if suite.b2u and is_b2_case
                    else item.startswith(case)
                )
            ]
            final_checkpoint = case_checkpoints[-1] if case_checkpoints else case + "0"
            records = scanner.inventory(
                root / "outputs",
                {string(item) for item in sequence(result["required_artifacts"])},
                bundle,
                unsafe_tmp=case == "Q3",
                b2_checkpoint=final_checkpoint if is_b2_case else None,
                b2_certificate=(root / "inputs/server.pem").read_text("ascii")
                if is_b2_case
                else None,
                b2u=suite.b2u and is_b2_case,
            )
            from artifact_scan import verify_input_inventory

            records.extend(
                verify_input_inventory(
                    root / "inputs",
                    {
                        string(mapping(item)["path"]): mapping(item)["sha256"]
                        for item in sequence(registry["entries"])
                    },
                    retained_artifacts=final_artifact_records
                    if suite.key_material
                    else None,
                )
            )
            for outer_artifact in sorted(root.iterdir()):
                if outer_artifact.name not in ("inputs", "outputs"):
                    require(
                        outer_artifact.is_file() and not outer_artifact.is_symlink(),
                        "canonical_outer_artifact_type",
                    )
                    outer_record = scanner.artifact(outer_artifact)
                    records.append(outer_record)
                    if is_b2_case and outer_record["check"] == "match":
                        from artifact_scan import (
                            b2_artifact_findings,
                            b2u_artifact_findings,
                        )

                        scanner.b2_unexpected_inventory_channels.update(
                            string(item["channel"]) for item in scanner.occurrences
                        )
                        late_scan_findings.extend(
                            (
                                b2u_artifact_findings
                                if suite.b2u
                                else b2_artifact_findings
                            )(
                                evidence,
                                scanner,
                                final_checkpoint,
                                outer_artifact.relative_to(evidence).as_posix(),
                                outer_record,
                                "",
                                outer_artifact=True,
                            )
                        )
            if is_b2_case and scanner.b2_unexpected_inventory_channels:
                # Preserve the case owner of complete negative ALL evidence
                # without discarding its already verified execution counts.
                b2_final_negative_cases.add(case)
            known_leaks.update(
                scanner.b2_unexpected_inventory_channels
                if is_b2_case
                else scanner.matches
            )
            retained = sum(
                integer(mapping(record)["bytes"])
                for record in records
                if mapping(record)["exists"]
            )
            physical_bytes += retained
            if case in C5_CASES:
                c5_bytes[case] += retained
            elif case != "LC" and not is_b2_case:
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
                for case in (C5_CASES if suite.c5 else ("C5C", *key_cases))
                if case + "0" in checkpoints
            )
            if suite.c5 or suite.key_material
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
            if suite.c5 or suite.key_material:
                require(
                    time.monotonic() - final_scan_started <= 120,
                    "c5_canonical_deadline",
                )
            is_c5 = checkpoint.startswith("C5")
            is_b2 = suite.key_material and checkpoint in key_checkpoints
            is_b2u = suite.b2u and is_b2
            case = (
                B2U_CHECKPOINT_CASES[checkpoint]
                if is_b2u
                else checkpoint[:3]
                if is_c5 or is_b2
                else "LC"
            )
            initial = checkpoint == case + "0"
            if initial:
                previous_hash = None
                registry_name = (
                    case + "-initial-registry.json"
                    if is_c5 or is_b2
                    else "initial-registry.json"
                )
                previous_registry = mapping(
                    strict_json((root / registry_name).read_bytes())
                )
            stage = (
                case + "_" + ("B" if initial else key_command(checkpoint).stage)
                if is_b2
                else case + "_" + ("B" if initial else c5_command(checkpoint).stage)
                if is_c5
                else "LC1"
                if initial
                else lifecycle_command(checkpoint).stage
            )
            scanner = stage_scanners.setdefault(
                stage,
                Scanner(
                    suite_canaries,
                    collect_locations=is_b2,
                    collect_spans=is_b2u,
                    retained_artifacts=final_artifact_records
                    if suite.key_material
                    else None,
                    retained_failed_occurrences=failed_scan_occurrences
                    if is_b2
                    else None,
                ),
            )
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
            registry_extends(
                previous_registry, generation, c5=suite.c5, b2=suite.b2, b2u=suite.b2u
            )
            registry_extends(
                generation,
                final_registries[case],
                c5=suite.c5,
                b2=suite.b2,
                b2u=suite.b2u,
            )
            require(
                mapping(record["input_binding"])[
                    "regular_inputs_manifest_sha256" if is_b2 else "registry_sha256"
                ]
                == sha256(encode(previous_registry)),
                "canonical_registry_binding",
            )
            previous_registry = generation
            if is_b2u:
                from contract import b2u_epoch
                from synthetic_api import b2u_configuration

                epoch = b2u_epoch(checkpoint)
                bound_input = mapping(record["input_binding"])
                expected_zero = encode(
                    b2u_configuration(
                        case,
                        (evidence / case / "inputs/ca.pem").read_text("ascii"),
                        case_canaries[case],
                    )
                )
                registered = {
                    string(mapping(item)["path"]): mapping(item)
                    for item in sequence(generation["entries"])
                }
                for number in range(epoch + 1):
                    generation_name = f"b2u-configuration-{number}.json"
                    expected_bytes = expected_zero if number == 0 else b"null\n"
                    require(
                        generation_name in registered,
                        "b2u_canonical_generation_registry",
                    )
                    entry = registered[generation_name]
                    require(
                        entry["sha256"] == sha256(expected_bytes)
                        and entry["bytes"] == len(expected_bytes)
                        and entry["checkpoint_id"]
                        == (None if number == 0 else case + "_U_01"),
                        "b2u_canonical_generation_origin",
                    )
                    verify_snapshot_copy(
                        evidence / case / "inputs" / generation_name,
                        entry["sha256"],
                        entry["bytes"],
                    )
                require(
                    bound_input["input_epoch"] == epoch
                    and bound_input["configuration_sha256"]
                    == sha256(expected_zero if epoch == 0 else b"null\n")
                    and bound_input["previous_generation_sha256"]
                    == (sha256(expected_zero) if epoch else None)
                    and (epoch == 1 or "b2u-configuration-1.json" not in registered),
                    "b2u_canonical_generation_binding",
                )
                if epoch:
                    prior = checkpoint_records[case + "_N_05"]
                    require(
                        prior["sealed"] is True
                        and prior["validity"] == "valid"
                        and prior["operation_result"] == "expected"
                        and prior["completion_state"] == "complete"
                        and mapping(prior["input_binding"])["configuration_sha256"]
                        == sha256(expected_zero),
                        "b2u_canonical_generation_seal",
                    )
            if is_c5 and not initial:
                verify_c5_responses(
                    evidence / case / "inputs",
                    checkpoint,
                    sequence(record["response_observations"]),
                    case_canaries[case],
                    complete=record["completion_state"] == "complete",
                )
            if is_b2 and not initial:
                from artifact_scan import verify_b2_responses, verify_b2u_responses

                (verify_b2u_responses if is_b2u else verify_b2_responses)(
                    evidence / case / "inputs",
                    checkpoint,
                    sequence(record["response_observations"]),
                    case_canaries[case],
                    complete=record["completion_state"] == "complete",
                )
            checkpoint_bytes = 0
            rescanned_findings: list[JSON] = []
            original_findings: list[JSON] = []
            available_originals: set[str] = set()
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
                    json_capture = (
                        is_b2
                        and path.name
                        in (
                            "version.stdout",
                            "schema.stdout",
                            "show_plan.stdout",
                            "show_state.stdout",
                            "output.stdout",
                        )
                        and path.parent.name
                        in (("B", "N", "U", "V") if is_b2u else ("B", "N", "R", "E"))
                        and path.parent.parent.name == "capture"
                    )
                    copied_record = scanner.artifact(path, json_output=json_capture)
                if suite.key_material and artifact["format"] == "empty_shell":
                    final_artifact_records[path.absolute().as_posix()] = copied_record
                if is_b2:
                    from artifact_scan import (
                        b2_artifact_findings,
                        b2u_artifact_findings,
                    )

                    copied_record.update(
                        {key: artifact[key] for key in ("logical_class", "expected")}
                    )
                    require(
                        all(
                            copied_record[key] == artifact[key] for key in copied_record
                        ),
                        "b2_final_snapshot_metadata_changed",
                    )
                    if not initial and artifact["format"] != "empty_shell":
                        findings = (
                            b2u_artifact_findings if is_b2u else b2_artifact_findings
                        )(
                            evidence,
                            scanner,
                            checkpoint,
                            relative_path(artifact["copy_path"]),
                            copied_record,
                            (evidence / case / "inputs/server.pem").read_text("ascii"),
                            snapshot=artifact,
                        )
                        rescanned_findings.extend(findings)
                        if is_b2u:
                            from artifact_scan import b2u_original_findings_from_copy

                            original_findings.extend(
                                b2u_original_findings_from_copy(
                                    scanner,
                                    checkpoint,
                                    artifact,
                                    findings,
                                    (evidence / case / "inputs/server.pem").read_text(
                                        "ascii"
                                    ),
                                )
                            )
                            available_originals.add(
                                relative_path(artifact["original_path"])
                            )
                            late_scan_findings.extend(
                                item
                                for item in findings
                                if mapping(item)["expected"] is False
                            )
                        known_leaks.update(
                            string(mapping(item)["channel"])
                            for item in findings
                            if mapping(item)["expected"] is False
                        )
                    elif copied_record["check"] == "match":
                        known_leaks.update(scanner.matches)
                all_artifacts.append(copied_record)
                checkpoint_bytes += integer(copied_record["bytes"])
            if is_b2 and not initial:
                from contract import validate_b2u_finding_manifest

                expected_files.add("findings.json")
                finding_manifest = (
                    validate_b2u_finding_manifest
                    if is_b2u
                    else validate_b2_finding_manifest
                )(strict_json((folder / "findings.json").read_bytes()))
                require(
                    finding_manifest["source_hashes"] == hashes
                    and finding_manifest["originals_manifest_sha256"]
                    == checkpoint_hashes[checkpoint]
                    and finding_manifest["checkpoint_id"] == checkpoint
                    and finding_manifest["complete"]
                    is (record["sealed"] is True and record["validity"] == "valid")
                    and (
                        finding_manifest["complete"] is True
                        or (
                            stopped
                            and record["validity"] == "invalid"
                            and record["sealed"] is False
                            and record["proof_result"] == "invalid"
                            and record["completion_state"] == "stopped"
                        )
                    ),
                    "b2_final_finding_manifest_binding",
                )
                recorded_copies = [
                    item
                    for item in sequence(finding_manifest["findings"])
                    if string(mapping(item)["artifact_ref"]).startswith("checkpoints/")
                ]
                require(
                    encode(recorded_copies) == encode(rescanned_findings),
                    "b2_final_finding_copy_inventory",
                )
                if is_b2u:
                    from artifact_scan import (
                        b2u_require_hazard_evidence,
                        b2u_scan_input_originals,
                    )

                    input_findings: list[JSON] = []
                    input_failures: list[str] = []
                    available_originals.update(
                        b2u_scan_input_originals(
                            evidence,
                            checkpoint,
                            generation,
                            suite_canaries,
                            (evidence / case / "inputs/server.pem").read_text("ascii"),
                            input_findings,
                            input_failures,
                        )
                    )
                    late_scan_findings.extend(
                        item
                        for item in input_findings
                        if mapping(item)["expected"] is False
                    )
                    known_leaks.update(
                        string(mapping(item)["channel"])
                        for item in input_findings
                        if mapping(item)["expected"] is False
                    )
                    require(not input_failures, "b2u_final_input_scan_incomplete")
                    recorded_originals = [
                        item
                        for item in sequence(finding_manifest["findings"])
                        if not string(mapping(item)["artifact_ref"]).startswith(
                            "checkpoints/"
                        )
                    ]
                    require(
                        encode(recorded_originals)
                        == encode(original_findings + input_findings),
                        "b2u_final_finding_original_inventory",
                    )
                    if (
                        record["validity"] == "valid"
                        and record["operation_result"] == "expected"
                    ):
                        b2u_require_hazard_evidence(
                            checkpoint,
                            original_findings + input_findings + rescanned_findings,
                            available_originals,
                        )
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
                if (suite.c5 or suite.key_material) and name == "manifest.json":
                    require(
                        metadata["sha256"] == checkpoint_hashes[checkpoint],
                        "c5_canonical_manifest_projection_binding",
                    )
                    snapshot_ranges[checkpoint] = (snapshot_start, snapshot_stop)
            if is_b2:
                from contract import validate_b2u_manifest_ref

                b2_manifest_refs[checkpoint] = (
                    validate_b2u_manifest_ref if is_b2u else validate_b2_manifest_ref
                )(
                    {
                        "checkpoint_id": checkpoint,
                        "path": "checkpoints/" + checkpoint + "/manifest.json",
                        "sha256": checkpoint_hashes[checkpoint],
                        "physical_count": snapshot_stop - snapshot_start,
                        "physical_bytes": sum(
                            integer(mapping(item)["bytes"])
                            for item in all_artifacts[snapshot_start:snapshot_stop]
                        ),
                        "sequence_start": snapshot_start,
                        "sequence_end": snapshot_stop,
                        "complete": record["sealed"] is True
                        and record["validity"] == "valid",
                    }
                )
                if not initial:
                    metadata = scanner.artifact(folder / "findings.json")
                    all_artifacts.append(metadata)
                    checkpoint_bytes += integer(metadata["bytes"])
                    if metadata["check"] == "match":
                        known_leaks.update(scanner.matches)
            physical_bytes += checkpoint_bytes
            if is_c5:
                c5_bytes[case] += checkpoint_bytes
            if not is_b2:
                known_leaks.update(scanner.matches)
        scanner = Scanner(
            suite_canaries,
            retained_artifacts=final_artifact_records if suite.key_material else None,
        )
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
        if suite.c5 or suite.key_material:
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
            physical_bytes <= (1207959552 if suite.b2u else 1610612736)
            and time.monotonic() - suite_started <= (2400 if suite.b2u else 3000),
            "canonical_suite_limits",
        )
        if suite.key_material:
            require(
                list(b2_manifest_refs)
                == [name for name in checkpoints if name in key_checkpoints],
                "b2_final_manifest_ref_inventory",
            )
            allocations: dict[str, int] = {
                "compatibility": 0,
                "outer": 0,
                **{case: 0 for case in key_cases},
            }
            physical_files = 0
            key_checkpoint_owners = {
                **B2U_CHECKPOINT_CASES,
                **{case + "-initial-registry.json": case for case in B2U_CASES},
            }
            for path in evidence.rglob("*"):
                if not path.is_file() or path.is_symlink():
                    continue
                physical_files += 1
                relative = path.relative_to(evidence).parts
                owner = (
                    key_checkpoint_owners.get(relative[1], "compatibility")
                    if suite.b2u and relative[0] == "checkpoints" and len(relative) > 1
                    else relative[1][:3]
                    if relative[0] == "checkpoints" and len(relative) > 1
                    else relative[0]
                )
                allocation = (
                    owner
                    if owner in key_cases
                    else "outer"
                    if len(relative) == 1
                    else "compatibility"
                )
                allocations[allocation] += path.stat().st_size
            require(
                physical_files <= 12000
                and allocations["compatibility"] <= 805306368
                and allocations["outer"] <= 134217728
                and all(allocations[case] <= 134217728 for case in key_cases)
                and sum(allocations[case] for case in key_cases)
                <= (268435456 if suite.b2u else 671088640),
                "b2_final_physical_allocation",
            )
        if stopped_json_failures:
            # The whole bounded inventory walk finished, but these original
            # captures still have incomplete decoding and cannot certify proof.
            raise Invalid(next(iter(stopped_json_failures.values())))
        canonical_complete = True
        if not stopped and known_leaks:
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
        from contract import C5_VARIANTS, b2_selector, b2u_selector, packet_suite

        if suite.key_material and case_id in key_cases:
            configuration.update(
                {
                    "stage_id": None,
                    key_prefix + "_selector": (
                        b2u_selector if suite.b2u else b2_selector
                    )(case_id),
                }
            )
        elif suite.c5 or suite.key_material:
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
        nonlocal b2_primary_safe_code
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
        first_fault_code: str | None = None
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
                nonlocal first_fault_code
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
                        if suite.key_material and first_fault_code is None:
                            first_fault_code = reference(fault["fault"])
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

                    credential_case = (
                        case == "LC"
                        or suite.c5
                        and case in C5_CASES
                        or suite.key_material
                        and case in ("C5C", *key_cases)
                    )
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
                        owned_checkpoint = (
                            B2U_CHECKPOINT_CASES.get(next_checkpoint) == case
                            if suite.b2u and case in key_cases
                            else next_checkpoint.startswith(case)
                        )
                        if owned_checkpoint and (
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
                                if (
                                    suite.key_material
                                    and case in key_cases
                                    and command == "apply"
                                ):
                                    require(
                                        sealed_registry is not None
                                        and checkpoint not in b2_admitted_plans,
                                        "b2_parent_repeated_or_unsealed_apply",
                                    )
                                    assert sealed_registry is not None
                                    admission_canaries = {
                                        name: string(marker)
                                        for name, marker in mapping(
                                            strict_json(
                                                (
                                                    instance.evidence
                                                    / "inputs/synthetic-inputs.json"
                                                ).read_bytes()
                                            )
                                        ).items()
                                    }
                                    for previous_case in sorted(
                                        name
                                        for name in verified_names
                                        if name in created_names
                                    ):
                                        previous_channels = mapping(
                                            strict_json(
                                                (
                                                    evidence
                                                    / previous_case
                                                    / "inputs/synthetic-inputs.json"
                                                ).read_bytes()
                                            )
                                        )
                                        for (
                                            channel,
                                            marker,
                                        ) in previous_channels.items():
                                            admission_canaries[
                                                previous_case + "_" + channel
                                            ] = string(marker)
                                    admission_stage = (
                                        case + "_" + key_command(checkpoint).stage
                                    )
                                    verification_started = time.monotonic()
                                    try:
                                        admitted_plan = b2_verify_plan_admission(
                                            evidence,
                                            source,
                                            checkpoint,
                                            checkpoint_records,
                                            checkpoint_hashes,
                                            sealed_registry,
                                            hashes,
                                            admission_canaries,
                                            b2u=suite.b2u,
                                        )
                                    finally:
                                        stage_scan_seconds[admission_stage] = (
                                            stage_scan_seconds.get(admission_stage, 0.0)
                                            + time.monotonic()
                                            - verification_started
                                        )
                                    require(
                                        sum(
                                            seconds
                                            for name, seconds in stage_scan_seconds.items()
                                            if name.startswith(case + "_")
                                        )
                                        <= 120,
                                        "b2_parent_case_scan_deadline",
                                    )
                                    b2_admitted_plans[checkpoint] = admitted_plan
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
                    (2400 if suite.b2u else 3000)
                    if suite.lifecycle
                    and (c5_started is not None or b2_started is not None)
                    else 900
                )
                if c5_started is not None and b2_started is None:
                    suite_deadline |= now - c5_started > 1200
                if b2_started is not None:
                    suite_deadline |= now - b2_started > (600 if suite.b2u else 1200)
                if suite.lifecycle and instance.configuration["case_id"] == "LC":
                    from contract import CHECKPOINT_IDS, lifecycle_command

                    index = min(len(checkpoint_records), len(CHECKPOINT_IDS) - 1)
                    stage = (
                        "LC1"
                        if index == 0
                        else lifecycle_command(CHECKPOINT_IDS[index]).stage
                    )
                    case_deadline = now - stage_starts.setdefault(stage, now) > 300
                    suite_deadline = now - suite_started > (2400 if suite.b2u else 3000)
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
        if suite.key_material and instance.configuration["mode"] == "case":
            result_path = instance.evidence / "result.json"
            if result_path.is_file():
                results[string(instance.configuration["case_id"])] = mapping(
                    strict_json(result_path.read_bytes())
                )
        require(not timed_out, "native_deadline")
        if (
            suite.key_material
            and fault_seen
            and not expected_fault
            and b2_primary_safe_code is None
        ):
            b2_primary_safe_code = first_fault_code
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
        selected_case = string(instance.configuration["case_id"])
        is_b2_case = suite.key_material and selected_case in key_cases
        scanner = Scanner(
            canaries,
            collect_locations=is_b2_case,
            collect_spans=suite.b2u and is_b2_case,
        )
        scanned_checkpoints = [
            name
            for name in checkpoint_records
            if (
                B2U_CHECKPOINT_CASES.get(name) == selected_case
                if suite.b2u and is_b2_case
                else name.startswith(selected_case)
            )
        ]
        inventory_checkpoint = (
            (scanned_checkpoints[-1] if scanned_checkpoints else selected_case + "0")
            if is_b2_case
            else None
        )
        final_artifacts = scanner.inventory(
            instance.evidence / "outputs",
            {string(value) for value in sequence(result["required_artifacts"])},
            bundle,
            unsafe_tmp=selected_case == "Q3",
            b2_checkpoint=inventory_checkpoint,
            b2_certificate=(
                (instance.evidence / "inputs/server.pem").read_text("ascii")
                if is_b2_case
                else None
            ),
            b2u=suite.b2u and is_b2_case,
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
                outer_metadata = scanner.artifact(artifact)
                final_artifacts.append(outer_metadata)
                if is_b2_case and outer_metadata["check"] == "match":
                    scanner.b2_unexpected_inventory_match = True
                    scanner.b2_unexpected_inventory_channels.update(
                        string(item["channel"]) for item in scanner.occurrences
                    )
        require(
            sum(
                integer(mapping(item)["bytes"]) if mapping(item)["exists"] else 0
                for item in all_artifacts + final_artifacts
            )
            <= (
                1207959552
                if suite.b2u
                else 1610612736
                if suite.c5 or suite.b2
                else 536870912
            ),
            "suite_artifact_limit",
        )
        all_artifacts.extend(final_artifacts)
        result["artifacts"] = final_artifacts
        unexpected_channels = (
            scanner.b2_unexpected_inventory_channels if is_b2_case else scanner.matches
        )
        known_leaks.update(unexpected_channels)
        verified_names.add(instance.evidence.name)
        if unexpected_channels or (result.get("exit") == 1 and not expected_fault):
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
            b2_admitted_exit,
            c5_count_evidence,
            validate_b2_actual_exit,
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
                admission = indexed[command]
                item = (
                    b2_admitted_exit(
                        string(admission["checkpoint_id"]), admission["actual_exit"]
                    )
                    if suite.key_material
                    else mapping(admission["actual_exit"])
                )
                outcome = {**item, "command_id": command}
                validate_b2_actual_exit(outcome, incomplete=suite.key_material)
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

    def key_final_inventory(*, synchronize: bool = False) -> Record:
        from contract import b2_final_inventory, b2u_final_inventory

        if suite.b2u:
            require(
                final_scan_started is not None, "b2u_final_scan_deadline_unavailable"
            )
            assert final_scan_started is not None
            return b2u_final_inventory(
                evidence,
                bundle,
                deadline=final_scan_started + 120.0,
                synchronize=synchronize,
            )
        return b2_final_inventory(evidence, bundle, synchronize=synchronize)

    def terminal_record(
        status: str, reason: str | None, complete_evidence: bool
    ) -> Record:
        if suite.key_material:
            from contract import validate_b2_terminal, validate_b2u_terminal

            return (validate_b2u_terminal if suite.b2u else validate_b2_terminal)(
                {
                    "schema": key_prefix + "_terminal_v1",
                    "suite": SUITE,
                    "profile": PROFILE,
                    "result": "proof_complete_hazards_excluded"
                    if status == "valid_pass"
                    else status,
                    "proof_completion": "complete"
                    if status == "valid_pass"
                    else "incomplete",
                    "operation_admissibility": "exclusions_required"
                    if status == "valid_pass"
                    else "blocked",
                    "source_hashes": hashes,
                    "run_ref": "run.json",
                    "summary_ref": "summary.json",
                    "run_sha256": record_hashes["run_sha256"],
                    "summary_sha256": record_hashes["summary_sha256"],
                    "primary_safe_code": b2_primary_safe_code,
                    "finalization_safe_code": b2_finalization_safe_code,
                    "settlement": "pending"
                    if status == "valid_pass"
                    else "quarantined",
                }
            )
        # The compatibility terminal retains its independently frozen schema.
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
        compatibility_names = (
            LIFECYCLE_SUITE_CONTRACT.cases
            if suite.c5 or suite.key_material
            else CASE_IDS
        )
        for name in compatibility_names:
            if (suite.c5 or suite.key_material) and name not in verified_names:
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
                all_artifacts,
                snapshot_ranges,
                checkpoint_hashes,
                b2=suite.b2,
                b2u=suite.b2u,
                retained_failure=suite.key_material and not complete,
            )
            if suite.c5 or suite.key_material
            else all_artifacts,
            "residual_gates": list(RESIDUAL_GATES),
        }
        if suite.lifecycle:
            from contract import LIFECYCLE_STAGES

            stages: list[JSON] = []
            for stage in LIFECYCLE_STAGES:
                if (suite.c5 or suite.key_material) and "LC" not in verified_names:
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
        if suite.key_material:
            from contract import B2_COMPATIBILITY_CHECKPOINTS, COMMAND_IDS

            compatibility = c5_case_result(
                "C5C",
                results.get("C5C"),
                checkpoint_records,
                admissions,
                namespace_started="C5C" in created_names,
                verified="C5C" in verified_names,
                b2=True,
            )
            b2_results: list[JSON] = [
                b2_case_result(
                    case,
                    checkpoint_records,
                    admissions,
                    b2_manifest_refs,
                    namespace_started=case in created_names,
                    verified=case in verified_names,
                    primary_safe_code=b2_primary_safe_code,
                    finalization_safe_code=b2_finalization_safe_code,
                    final_scan_negative=case in b2_final_negative_cases,
                    b2u=suite.b2u,
                )
                for case in key_cases
            ]
            summary.update(
                {
                    "compatibility_c5": compatibility,
                    key_prefix + "_results": b2_results,
                    "completion_state": "complete" if complete else "stopped",
                    "terminal_ref": "terminal.json",
                    "proof_completion": "complete" if complete else "incomplete",
                    "operation_admissibility": "exclusions_required"
                    if complete
                    else "blocked",
                    "primary_safe_code": b2_primary_safe_code,
                    "finalization_safe_code": b2_finalization_safe_code,
                    "finding_manifest_refs": [
                        reference
                        for case_result in b2_results
                        for stage_result in sequence(mapping(case_result)["stages"])
                        for reference in sequence(mapping(stage_result)["finding_refs"])
                    ],
                }
            )
            parent_counts = [
                mapping(mapping(item)["request_counts"])
                for item in [*cases, compatibility]
            ]
            provider_ran = any(
                item["attempted"] is None for item in parent_counts
            ) or any(
                mapping(item)["checkpoint_id"] == row.checkpoint
                and (row.stage != "B" or row.command not in COMMAND_IDS[:3])
                for row in key_commands
                for item in admissions
            )
            totals = counters(provider_ran)
            for field in COUNTERS:
                if field not in CLIENT_COUNTERS:
                    observations = [item[field] for item in parent_counts] + [
                        0
                        if mapping(item)["validity"] == "not_started"
                        else None
                        if mapping(item)["observed_counts"] is None
                        else mapping(mapping(item)["observed_counts"])[field]
                        for item in b2_results
                    ]
                    totals[field] = (
                        None
                        if any(item is None for item in observations)
                        else sum(integer(item) for item in observations)
                    )
            summary["totals"] = {
                "request_counts": totals,
                "client_stage_counts": client_stages(provider_ran),
                "uncertainty": uncertainties(provider_ran, "aggregate")
                + [
                    {
                        "field": field,
                        "scope": "aggregate",
                        "reason": "required_evidence_unavailable",
                    }
                    for field in COUNTERS
                    if field not in CLIENT_COUNTERS and totals[field] is None
                ],
            }
        validate_summary(
            strict_json(encode(summary)) if suite.c5 or suite.key_material else summary,
            suite,
        )
        if (suite.c5 or suite.key_material) and not complete:
            # A missing early endpoint can prevent a run record while the closed
            # summary remains independently producible. Publish it once before
            # attempting the endpoint-dependent record; retain its actual hash.
            path = evidence / "summary.json"
            if not path.exists():
                require(
                    final_scan_started is not None
                    and time.monotonic() - final_scan_started <= 120
                    and time.monotonic() - suite_started
                    <= (2400 if suite.b2u else 3000),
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
        if (suite.c5 or suite.key_material) and endpoint_case not in created_names:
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
                if not (suite.c5 or suite.key_material) or name in results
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
        if suite.key_material:
            from contract import validate_b2_record_sizes, validate_b2u_record_sizes

            run.update(
                {
                    "compatibility_c5_checkpoint_ids": list(
                        B2_COMPATIBILITY_CHECKPOINTS
                    ),
                    "compatibility_c5_checkpoint_manifests": {
                        name: checkpoint_hashes[name]
                        for name in B2_COMPATIBILITY_CHECKPOINTS
                        if name in checkpoint_hashes
                    },
                    key_prefix + "_checkpoint_ids": list(key_checkpoints),
                    key_prefix + "_checkpoint_manifests": {
                        name: checkpoint_hashes[name]
                        for name in key_checkpoints
                        if name in checkpoint_hashes
                    },
                    "case_endpoints": {
                        case: strict_json(
                            (evidence / case / "inputs/endpoint.json").read_bytes()
                        )
                        for case in ("C5C", *key_cases)
                        if case in created_names
                    },
                    **{
                        field: summary[field]
                        for field in (
                            "completion_state",
                            "terminal_ref",
                            "proof_completion",
                            "operation_admissibility",
                            "primary_safe_code",
                            "finalization_safe_code",
                        )
                    },
                }
            )
            (validate_b2u_record_sizes if suite.b2u else validate_b2_record_sizes)(
                run, summary
            )
        else:
            validate_run(run, suite)
        return (run, summary)

    def finalize_b2_failure(exc: BaseException) -> int:
        from contract import reference, sync_directory

        nonlocal b2_primary_safe_code, b2_finalization_safe_code
        nonlocal canonical_complete
        errors = (
            Failure,
            Invalid,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
            StopIteration,
        )
        retained_scan_findings: list[JSON] = []
        finalization_failures: list[JSON] = []

        def code(error: BaseException, fallback: str) -> str:
            if isinstance(error, (Failure, Invalid)):
                try:
                    return reference(str(error))
                except Invalid:
                    pass
            return fallback

        def finalization_error(error: BaseException, fallback: str) -> None:
            nonlocal b2_finalization_safe_code
            safe_code = code(error, fallback)
            failure: Record = {"phase": fallback, "safe_code": safe_code}
            if failure not in finalization_failures:
                finalization_failures.append(failure)
            if b2_finalization_safe_code is None:
                b2_finalization_safe_code = safe_code

        if b2_primary_safe_code is None:
            b2_primary_safe_code = next(
                (
                    string(record["primary_safe_code"])
                    for record in checkpoint_records.values()
                    if record.get("primary_safe_code") is not None
                ),
                None
                if suite.b2u and stopped_at == "finalization"
                else code(exc, "required_evidence_invalid"),
            )
        if suite.b2u and stopped_at == "finalization":
            finalization_error(exc, "b2u_final_evidence_incomplete")
        if not b2_custody_complete:
            finalization_error(exc, "b2_custody_evidence_incomplete")
        if b2_settlement_started:
            finalization_error(exc, "b2_success_settlement_incomplete")
        for instance in list(owned):
            try:
                lifetime = instance.terminate()
                instance.close_pipes()
                lifetime_records.append(lifetime)
                path = instance.evidence / "outer-lifetime.json"
                if not path.exists():
                    write_private(path, encode(lifetime))
            except errors as error:
                lifetime_records.append(
                    {"all_owned_dead": None, "reap_complete": False}
                )
                finalization_error(error, "b2_termination_evidence_incomplete")
            owned.remove(instance)
        if not canonical_complete and final_scan_started is None:
            try:
                final_lifecycle_scans(stopped=True)
            except errors as error:
                finalization_error(error, "b2_failure_canonical_incomplete")
        elif not canonical_complete:
            finalization_error(exc, "b2_failure_canonical_incomplete")
        # Preserve complete late negatives and the first failed decoder's
        # observed prefix in the existing failure envelope. Closed finding
        # manifests retain fixed checkpoint partitions and actual completeness;
        # sealed originals and control dispositions remain unchanged.
        known_leaks.update(
            string(item["channel"])
            for occurrences in failed_scan_occurrences.values()
            for item in occurrences
        )
        try:
            from artifact_scan import b2_artifact_findings, b2u_artifact_findings
            from contract import (
                validate_b2_finding_manifest,
                validate_b2u_finding_manifest,
            )

            partitions: dict[str, Record] = {}

            def partition(checkpoint: str, *, complete: bool) -> Record:
                command = key_command(checkpoint)
                require(
                    checkpoint in checkpoint_hashes,
                    "b2_failure_findings_unbound_checkpoint",
                )
                if checkpoint not in partitions:
                    partitions[checkpoint] = {
                        "schema": key_prefix + "_findings_v1",
                        "case_id": command.case_id,
                        "checkpoint_id": checkpoint,
                        "source_hashes": hashes,
                        "originals_manifest_ref": "checkpoints/"
                        + checkpoint
                        + "/manifest.json",
                        "originals_manifest_sha256": checkpoint_hashes[checkpoint],
                        "findings": [],
                        "complete": complete,
                    }
                elif not complete:
                    partitions[checkpoint]["complete"] = False
                return partitions[checkpoint]

            for raw_finding in late_scan_findings:
                finding = mapping(raw_finding)
                checkpoint = string(finding["command_id"])
                sequence(partition(checkpoint, complete=True)["findings"]).append(
                    finding
                )
                if finding["expected"] is False:
                    channel = string(finding["channel"])
                    known_leaks.add(
                        string(finding["case_id"]) + "_" + channel
                        if channel in ("T", "G", "HS", "HE", "ER")
                        else channel
                    )
            for name, occurrences in sorted(failed_scan_occurrences.items()):
                if not occurrences:
                    continue
                artifact_ref = Path(name).relative_to(evidence).as_posix()
                parts = Path(artifact_ref).parts
                checkpoint = (
                    parts[1]
                    if parts[0] == "checkpoints"
                    else next(
                        identity
                        for identity in reversed(checkpoint_records)
                        if identity.startswith(parts[0] + "_")
                    )
                )
                findings = (
                    b2u_artifact_findings if suite.b2u else b2_artifact_findings
                )(
                    evidence,
                    Scanner({}, collect_locations=True, collect_spans=suite.b2u),
                    checkpoint,
                    artifact_ref,
                    final_artifact_records[name],
                    "",
                    incomplete_occurrences=occurrences,
                )
                sequence(partition(checkpoint, complete=False)["findings"]).extend(
                    findings
                )
            retained_scan_findings.extend(
                (
                    validate_b2u_finding_manifest
                    if suite.b2u
                    else validate_b2_finding_manifest
                )(partitions[row.checkpoint])
                for row in key_commands
                if row.checkpoint in partitions
            )
        except errors as error:
            finalization_error(error, "b2_failure_scan_findings_incomplete")
        if not canonical_complete:
            try:
                retained, ranges, references, _ = b2_retained_final_projection(
                    evidence,
                    bundle,
                    final_artifact_records,
                    checkpoint_records,
                    checkpoint_hashes,
                    snapshot_ranges,
                    b2u=suite.b2u,
                    deadline=None
                    if final_scan_started is None
                    else final_scan_started + 120.0,
                )
                all_artifacts[:] = retained
                snapshot_ranges.clear()
                snapshot_ranges.update(ranges)
                b2_manifest_refs.clear()
                b2_manifest_refs.update(references)
            except errors as error:
                finalization_error(error, "b2_failure_inventory_incomplete")
                # The already scanned prefix survives even if physical hashing fails.
                all_artifacts[:] = list(final_artifact_records.values())
                snapshot_ranges.clear()
                for checkpoint in checkpoint_records:
                    if (
                        checkpoint.startswith("B2")
                        and checkpoint not in b2_manifest_refs
                    ):
                        b2_manifest_refs[checkpoint] = {
                            "checkpoint_id": checkpoint,
                            "path": "checkpoints/" + checkpoint + "/manifest.json",
                            "sha256": checkpoint_hashes[checkpoint],
                            "physical_count": 0,
                            "physical_bytes": 0,
                            "sequence_start": 0,
                            "sequence_end": 0,
                            "complete": False,
                        }
        counts_complete = (
            canonical_complete
            and all(name in verified_names for name in created_names)
            and reconciled_counts == aggregate
        )

        def quarantine(manifest_hash: str | None = None) -> None:
            budget.quarantine(
                counts_complete=counts_complete,
                completion={
                    "schema": key_prefix + "_completion_v1",
                    "grant": suite.grant,
                    "source_hashes": hashes,
                    "status": "quarantined",
                    "completion_kind": "none",
                    "observed": dict(budget.counts) if counts_complete else None,
                    "reserved": dict(suite.limits),
                    "final_manifest_ref": None
                    if manifest_hash is None
                    else "final-evidence.json",
                    "final_manifest_sha256": manifest_hash,
                    "primary_safe_code": b2_primary_safe_code,
                    "finalization_safe_code": b2_finalization_safe_code,
                },
            )

        quarantine_persisted = False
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
                        require(path.read_bytes() == raw, "b2_failure_record_readback")
            scanner = Scanner(suite_canaries, retained_artifacts=final_artifact_records)
            for name, validator in (
                ("run", validate_run),
                ("summary", validate_summary),
            ):
                path = evidence / (name + ".json")
                if path.is_file():
                    raw = path.read_bytes()
                    record_hashes[name + "_sha256"] = sha256(raw)
                    validator(strict_json(raw), suite)
                    scanner.artifact(path)
            known_leaks.update(scanner.matches)
        except errors as error:
            finalization_error(error, "b2_failure_records_incomplete")
        try:
            quarantine()
            quarantine_persisted = True
        except errors as error:
            finalization_error(error, "b2_quarantine_incomplete")
        if (
            final_scan_started is None
            or time.monotonic() - final_scan_started > 120
            or time.monotonic() - suite_started > (2400 if suite.b2u else 3000)
        ):
            finalization_error(
                Invalid("b2_failure_finalization_deadline"),
                "b2_failure_finalization_deadline",
            )
        complete_evidence = (
            isinstance(exc, Failure)
            and counts_complete
            and quarantine_persisted
            and b2_finalization_safe_code is None
            and all(value is not None for value in record_hashes.values())
            and all(
                mapping(value).get("all_owned_dead") is True
                and mapping(value).get("reap_complete") is True
                for value in lifetime_records
            )
        )
        terminal_written = False
        try:
            status = "valid_fail" if complete_evidence else "invalid"
            raw = encode(
                terminal_record(status, b2_primary_safe_code, complete_evidence)
            )
            path = evidence / "terminal.json"
            if path.exists():
                previous = evidence / "terminal-before-failure.json"
                write_private(previous, path.read_bytes())
                pending = evidence / "terminal-failure.pending"
                write_private(pending, raw)
                os.replace(pending, path)
            else:
                write_private(path, raw)
            sync_directory(evidence)
            require(path.read_bytes() == raw, "b2_failure_terminal_readback")
            scanner = Scanner(suite_canaries, retained_artifacts=final_artifact_records)
            scanner.artifact(path)
            known_leaks.update(scanner.matches)
            terminal_written = True
        except errors as error:
            finalization_error(error, "b2_failure_terminal_incomplete")
            complete_evidence = False
            # A write or fsync can fail after leaving a complete valid-fail
            # payload. Retain that uncertain version and attempt one Invalid
            # replacement; never bind quarantine to the stale disposition.
            try:
                terminal_path = evidence / "terminal.json"
                if terminal_path.exists():
                    write_private(
                        evidence / "terminal-before-write-failure.json",
                        terminal_path.read_bytes(),
                    )
                pending = evidence / "terminal-invalid.pending"
                raw_invalid = encode(
                    terminal_record("invalid", b2_primary_safe_code, False)
                )
                write_private(pending, raw_invalid)
                os.replace(pending, terminal_path)
                sync_directory(evidence)
                require(
                    terminal_path.read_bytes() == raw_invalid,
                    "b2_invalid_terminal_readback",
                )
                scanner = Scanner(
                    suite_canaries, retained_artifacts=final_artifact_records
                )
                scanner.artifact(terminal_path)
                known_leaks.update(scanner.matches)
                terminal_written = True
            except errors as invalid_terminal_error:
                finalization_error(
                    invalid_terminal_error, "b2_invalid_terminal_incomplete"
                )
        try:
            failure_record: Record = {
                "profile": PROFILE,
                "source_hashes": hashes,
                "validity": "valid" if complete_evidence else "invalid",
                "exit": 1 if complete_evidence else 2,
                "primary_safe_code": b2_primary_safe_code,
                "finalization_safe_code": b2_finalization_safe_code,
                "stopped_at": stopped_at,
                "checkpoint_manifests": checkpoint_hashes,
                "finalization_failures": finalization_failures,
                "retained_scan_findings": retained_scan_findings,
                "command_admissions": []
                if budget.current is None
                else budget.current["checkpoint_admissions"],
                "owned_lifetimes": lifetime_records,
                "known_leak_channels": [
                    cast(JSON, channel) for channel in sorted(known_leaks)
                ],
                "quarantine_persisted": quarantine_persisted,
                "terminal_produced": terminal_written,
                "record_hashes": record_hashes,
                "finalization_elapsed_ms": None
                if final_scan_started is None
                else int((time.monotonic() - final_scan_started) * 1000),
            }
            write_private(evidence / "failure.json", encode(failure_record))
            Scanner(suite_canaries).artifact(evidence / "failure.json")
            require(terminal_written, "b2_failure_terminal_unavailable")
            physical = key_final_inventory(synchronize=True)
            path = evidence / "final-evidence.json"
            if path.exists():
                write_private(
                    evidence / "final-evidence-before-failure.json", path.read_bytes()
                )
                physical = key_final_inventory(synchronize=True)
            manifest: Record = {
                "schema": "b2_final_evidence_v1",
                "source_hashes": hashes,
                "files": physical,
                "physical_count": len(physical),
                "physical_bytes": sum(
                    integer(mapping(item)["bytes"]) for item in physical.values()
                ),
            }
            raw = encode(manifest)
            strict_json(raw)
            require(len(physical) < 12000, "b2_failure_manifest_file_ceiling")
            if path.exists():
                pending = evidence / "final-evidence-failure.pending"
                write_private(pending, raw)
                os.replace(pending, path)
            else:
                write_private(path, raw)
            sync_directory(evidence)
            require(path.read_bytes() == raw, "b2_failure_manifest_readback")
            Scanner(suite_canaries).artifact(path)
            # Count and sync the manifest itself before binding a quarantine
            # completion to this physical tree, just as successful settlement does.
            require(
                key_final_inventory(synchronize=True) == physical,
                "b2_failure_final_inventory_changed",
            )
            require(
                final_scan_started is not None
                and time.monotonic() - final_scan_started <= 120
                and time.monotonic() - suite_started <= (2400 if suite.b2u else 3000),
                "b2_failure_finalization_deadline",
            )
            quarantine(sha256(raw))
            quarantine_persisted = True
        except errors as error:
            finalization_error(error, "b2_failure_final_evidence_incomplete")
            complete_evidence = False
            try:
                quarantine()
                quarantine_persisted = True
            except errors as quarantine_error:
                finalization_error(quarantine_error, "b2_quarantine_incomplete")
                quarantine_persisted = False
            try:
                if terminal_written:
                    terminal_path = evidence / "terminal.json"
                    previous = evidence / "terminal-before-finalization-failure.json"
                    write_private(previous, terminal_path.read_bytes())
                    pending = evidence / "terminal-finalization-failure.pending"
                    raw_invalid = encode(
                        terminal_record("invalid", b2_primary_safe_code, False)
                    )
                    write_private(pending, raw_invalid)
                    os.replace(pending, terminal_path)
                    sync_directory(evidence)
                    require(
                        terminal_path.read_bytes() == raw_invalid,
                        "b2_invalid_terminal_readback",
                    )
                late_failure: Record = {
                    "profile": PROFILE,
                    "source_hashes": hashes,
                    "result": "invalid",
                    "exit": 2,
                    "primary_safe_code": b2_primary_safe_code,
                    "finalization_safe_code": b2_finalization_safe_code,
                    "finalization_failures": finalization_failures,
                    "record_hashes": record_hashes,
                    "quarantine_persisted": quarantine_persisted,
                    "previous_failure_ref": "failure.json",
                    "final_inventory_complete": False,
                }
                write_private(
                    evidence / "failure-finalization.json", encode(late_failure)
                )
                sync_directory(evidence)
            except errors:
                # An unavailable final write cannot authorize a retry or new credit.
                complete_evidence = False
        print(
            "B2 Failed: complete negative evidence retained; grant quarantined."
            if complete_evidence and quarantine_persisted
            else "B2 Invalid: required evidence or quarantine persistence incomplete."
        )
        return 1 if complete_evidence and quarantine_persisted else 2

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
        if suite.key_material:
            write_custody()
            b2_custody_complete = True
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
            if suite.key_material:
                from contract import B2_COMPATIBILITY_CHECKPOINTS

                c5_started = time.monotonic()
                results["C5C"] = drive(create_case("C5C", "C5C"))
                require(
                    list(checkpoint_records)
                    == [*CHECKPOINT_IDS, *B2_COMPATIBILITY_CHECKPOINTS],
                    "b2_missing_compatibility_checkpoint",
                )
                b2_started = time.monotonic()
                for case in key_cases:
                    require(
                        time.monotonic() - b2_started <= (600 if suite.b2u else 1200),
                        "b2_group_deadline",
                    )
                    results[case] = drive(create_case(case, case))
                require(
                    list(checkpoint_records) == list(suite.checkpoint_ids),
                    "b2_missing_checkpoint",
                )
            stopped_at = "finalization"
            final_lifecycle_scans(stopped=False)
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
            if suite.c5 or suite.key_material:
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
                <= (1207959552 if suite.b2u else 1610612736)
                and time.monotonic() - suite_started <= (2400 if suite.b2u else 3000),
                "terminal_record_limits",
            )
        require(not owned, "budget_before_complete_reap")
        if suite.key_material:
            from contract import sync_directory

            require(
                canonical_complete and final_scan_started is not None,
                "b2_settlement_before_final_scan",
            )
            assert final_scan_started is not None
            physical = key_final_inventory(synchronize=True)
            final_manifest: Record = {
                "schema": "b2_final_evidence_v1",
                "source_hashes": hashes,
                "files": physical,
                "physical_count": len(physical),
                "physical_bytes": sum(
                    integer(mapping(item)["bytes"]) for item in physical.values()
                ),
            }
            raw_final_manifest = encode(final_manifest)
            strict_json(raw_final_manifest)
            manifest_path = evidence / "final-evidence.json"
            write_private(manifest_path, raw_final_manifest)
            sync_directory(evidence)
            require(
                manifest_path.read_bytes() == raw_final_manifest,
                "b2_final_manifest_readback",
            )
            final_scanner = Scanner(suite_canaries)
            final_scanner.artifact(manifest_path)
            known_leaks.update(final_scanner.matches)
            require(not known_leaks, "b2_final_manifest_match")
            require(
                time.monotonic() - final_scan_started <= 120
                and time.monotonic() - suite_started <= (2400 if suite.b2u else 3000),
                "b2_final_manifest_deadline",
            )
            b2_settlement_started = True
            (budget.complete_b2u if suite.b2u else budget.complete_b2)(
                reconciled_counts,
                deadline=final_scan_started + 120.0,
            )
        else:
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
        if suite.key_material:
            return finalize_b2_failure(exc)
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
    except (Invalid, OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
        if isinstance(exc, Invalid) and str(exc) == "native_provider_archived":
            print("P0-BB blocked: Auth0 provider 1.56.0 is archived.")
        else:
            print("P0-BB Invalid: admission rejected.")
        sys.exit(2)
