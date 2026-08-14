"""Canonical fail-closed offline verification for credential-free CLI paths."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

import openai

from tools.verification.offline_isolation import (
    OfflineIsolationViolation,
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
SAMPLE_DIR = BACKEND_ROOT / "data" / "sample"

CLI_PATH_COUNT = 7
OUTPUT_FILE_NAMES: tuple[str, ...] = (
    "hades-report.md",
    "hades-report.json",
    "trails-first-chapter-report.md",
    "trails-first-chapter-report.json",
    "custom-report.md",
    "custom-report.json",
    "automatic-report.md",
    "automatic-report.json",
)

_COMMAND_IDS: tuple[str, ...] = (
    "examples-list",
    "examples-hades",
    "examples-trails-first-chapter",
    "custom-preview",
    "custom",
    "research-report-list",
    "research-report-synthetic-foundation",
)
_CURRENT_ANALYSIS_STEMS: tuple[str, ...] = (
    "hades-report",
    "trails-first-chapter-report",
    "custom-report",
)
_GUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}"
)
_SECRET_MARKERS: tuple[str, ...] = (
    "OPENAI_API_KEY",
    "GMI_IGDB_CLIENT_SECRET",
    "synthetic-not-a-secret",
    "synthetic-client",
    "synthetic-secret",
    "synthetic-analysis-model",
    "synthetic-report-model",
    "raw_provider",
    "raw provider",
    "raw_response",
    "browser_capture",
    "browser_capsule",
)
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?<![A-Za-z])sk-[A-Za-z0-9_-]{8,}"),
)
_PERSISTENCE_KEYS = frozenset(
    (
        "durable_run_history",
        "generated_snapshot",
        "generated_snapshots",
        "project_id",
        "project_manifest",
        "project_persistence",
        "project_storage",
        "report_history",
        "run_id",
        "run_record",
        "storage_root",
    )
)
_RAW_CAPTURE_KEYS = frozenset(
    (
        "browser_capture",
        "browser_capsule",
        "provider_payload",
        "raw_browser_capture",
        "raw_content",
        "raw_provider_response",
        "raw_response",
    )
)
_CHILD_BLOCK_MESSAGE = "Offline CLI verification child was blocked safely."
_CHILD_FAILURE_MESSAGE = "Offline CLI verification child command failed."
_VALIDATION_FAILURE_MESSAGE = "Offline CLI verification output validation failed."


class VerificationError(RuntimeError):
    """Fail-closed public error for the repository-owned verifier."""


@dataclass(frozen=True)
class ChildCommandResult:
    command_id: str
    returncode: int
    stdout: str
    stderr: str
    guard_attested: bool
    working_directory: Path


@dataclass(frozen=True)
class VerificationSummary:
    command_results: tuple[ChildCommandResult, ...]
    output_files: tuple[Path, ...]
    provider_call_count: int

    @property
    def cli_path_count(self) -> int:
        return len(self.command_results)


class ProcessRunner(Protocol):
    def __call__(
        self,
        args: Sequence[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
        text: bool,
        capture_output: bool,
        check: bool,
        shell: bool,
        encoding: str,
        errors: str,
    ) -> subprocess.CompletedProcess[str]: ...


def _is_within(path: Path, parent: Path) -> bool:
    path_text = os.path.normcase(str(path.resolve()))
    parent_text = os.path.normcase(str(parent.resolve()))
    try:
        return os.path.commonpath((path_text, parent_text)) == parent_text
    except ValueError:
        return False


def _validate_external_output_root(output_root: Path) -> Path:
    if output_root.is_symlink():
        raise VerificationError(
            "Offline CLI verification rejects a symbolic-link root."
        )
    resolved = output_root.resolve()
    if _is_within(resolved, REPOSITORY_ROOT):
        raise VerificationError(
            "Offline CLI verification requires a repository-external output root."
        )
    if _GUID_PATTERN.search(resolved.name) is None:
        raise VerificationError(
            "Offline CLI verification requires a GUID-scoped output root."
        )
    if resolved.exists():
        if not resolved.is_dir() or any(resolved.iterdir()):
            raise VerificationError(
                "Offline CLI verification requires an empty output root."
            )
    else:
        resolved.mkdir(parents=True)
    return resolved


def _validate_child_working_directory(working_directory: Path) -> None:
    resolved = working_directory.resolve()
    if _is_within(resolved, REPOSITORY_ROOT):
        raise OfflineIsolationViolation(
            "Offline CLI verification child working directory was not external."
        )
    if (resolved / ".env").exists() or any(resolved.iterdir()):
        raise OfflineIsolationViolation(
            "Offline CLI verification child working directory was not empty."
        )


def _make_child_working_directory(output_root: Path) -> Path:
    prefix = f"gmi-offline-cli-child-{uuid4()}-"
    working_directory = Path(
        tempfile.mkdtemp(prefix=prefix, dir=str(output_root.parent))
    ).resolve()
    _validate_child_working_directory(working_directory)
    return working_directory


def _remove_child_working_directory(working_directory: Path) -> None:
    resolved = working_directory.resolve()
    if _is_within(resolved, REPOSITORY_ROOT):
        raise VerificationError("Offline CLI child cleanup target was unsafe.")
    if not resolved.name.startswith("gmi-offline-cli-child-"):
        raise VerificationError("Offline CLI child cleanup target was not task-owned.")
    shutil.rmtree(resolved)
    if resolved.exists():
        raise VerificationError("Offline CLI child cleanup did not complete.")


def _output_paths(output_root: Path) -> dict[str, Path]:
    return {name: (output_root / name).resolve() for name in OUTPUT_FILE_NAMES}


def _build_cli_arguments(command_id: str, output_root: Path) -> list[str]:
    outputs = _output_paths(output_root)
    competitors = (SAMPLE_DIR / "competitors.csv").resolve()
    feedback = (SAMPLE_DIR / "player_feedback.txt").resolve()
    if command_id == "examples-list":
        return ["examples", "list"]
    if command_id == "examples-hades":
        return [
            "examples",
            "run",
            "hades",
            "--markdown-out",
            str(outputs["hades-report.md"]),
            "--json-out",
            str(outputs["hades-report.json"]),
        ]
    if command_id == "examples-trails-first-chapter":
        return [
            "examples",
            "run",
            "trails-first-chapter",
            "--markdown-out",
            str(outputs["trails-first-chapter-report.md"]),
            "--json-out",
            str(outputs["trails-first-chapter-report.json"]),
        ]
    custom_arguments = [
        "--title",
        "Custom Hades",
        "--competitors",
        str(competitors),
        "--feedback",
        str(feedback),
    ]
    if command_id == "custom-preview":
        return ["custom-preview", *custom_arguments]
    if command_id == "custom":
        return [
            "custom",
            *custom_arguments,
            "--markdown-out",
            str(outputs["custom-report.md"]),
            "--json-out",
            str(outputs["custom-report.json"]),
        ]
    if command_id == "research-report-list":
        return ["research-report", "list"]
    if command_id == "research-report-synthetic-foundation":
        return [
            "research-report",
            "run",
            "synthetic-foundation",
            "--markdown-out",
            str(outputs["automatic-report.md"]),
            "--json-out",
            str(outputs["automatic-report.json"]),
        ]
    raise VerificationError("Offline CLI verification received an unknown command ID.")


def _json_envelope(
    *,
    command_id: str,
    returncode: int,
    stdout: str,
    stderr: str,
    guard_attested: bool,
) -> str:
    return json.dumps(
        {
            "command_id": command_id,
            "returncode": returncode,
            "stdout": stdout,
            "stderr": stderr,
            "guard_attested": guard_attested,
        },
        ensure_ascii=False,
        sort_keys=True,
    )


def _execute_guarded_cli(
    command_id: str,
    output_root: Path,
    *,
    cli_main: Callable[[Sequence[str] | None], int] | None = None,
    install_guards: bool = True,
) -> tuple[int, str, str, bool]:
    if not install_guards:
        return 97, "", _CHILD_BLOCK_MESSAGE, False
    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()
    try:
        with installed_offline_cli_guards():
            attest_offline_cli_guards()
            if cli_main is None:
                from game_market_intel.cli import main as imported_cli_main

                cli_main = imported_cli_main
            with redirect_stdout(stdout_buffer), redirect_stderr(stderr_buffer):
                returncode = cli_main(_build_cli_arguments(command_id, output_root))
    except OfflineIsolationViolation:
        return 97, "", _CHILD_BLOCK_MESSAGE, True
    return returncode, stdout_buffer.getvalue(), stderr_buffer.getvalue(), True


def _child_main(command_id: str, output_root: Path) -> int:
    try:
        _validate_child_working_directory(Path.cwd())
        assert_canonical_offline_child_environment(os.environ, BACKEND_ROOT)
        resolved_output_root = output_root.resolve(strict=True)
        if _is_within(resolved_output_root, REPOSITORY_ROOT):
            raise OfflineIsolationViolation(
                "Offline CLI verification child received an unsafe output root."
            )
        returncode, stdout, stderr, guard_attested = _execute_guarded_cli(
            command_id,
            resolved_output_root,
        )
    except (OSError, OfflineIsolationViolation, VerificationError):
        returncode, stdout, stderr, guard_attested = (
            97,
            "",
            _CHILD_BLOCK_MESSAGE,
            False,
        )
    print(
        _json_envelope(
            command_id=command_id,
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            guard_attested=guard_attested,
        )
    )
    return returncode


def _run_child_process(
    command_id: str,
    output_root: Path,
    *,
    process_runner: ProcessRunner = subprocess.run,
) -> ChildCommandResult:
    working_directory = _make_child_working_directory(output_root)
    try:
        environment = build_offline_child_environment(BACKEND_ROOT)
        completed = process_runner(
            [
                sys.executable,
                "-m",
                "tools.verification.offline_cli_smoke",
                "_child",
                "--command-id",
                command_id,
                "--output-root",
                str(output_root),
            ],
            cwd=working_directory,
            env=environment,
            text=True,
            capture_output=True,
            check=False,
            shell=False,
            encoding="utf-8",
            errors="strict",
        )
        try:
            envelope = cast(dict[str, Any], json.loads(completed.stdout))
        except (TypeError, ValueError):
            return ChildCommandResult(
                command_id=command_id,
                returncode=completed.returncode or 97,
                stdout="",
                stderr=_CHILD_FAILURE_MESSAGE,
                guard_attested=False,
                working_directory=working_directory,
            )
        return ChildCommandResult(
            command_id=str(envelope.get("command_id", "")),
            returncode=completed.returncode,
            stdout=str(envelope.get("stdout", "")),
            stderr=str(envelope.get("stderr", "")),
            guard_attested=envelope.get("guard_attested") is True,
            working_directory=working_directory,
        )
    finally:
        _remove_child_working_directory(working_directory)


def _read_lf_text(path: Path) -> str:
    if not path.is_file() or path.stat().st_size == 0:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    data = path.read_bytes()
    if b"\r" in data or not data.endswith(b"\n") or data.endswith(b"\n\n"):
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE) from None


def _nested_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        mapping = cast(dict[object, object], value)
        return {str(key) for key in mapping} | {
            nested_key
            for nested in mapping.values()
            for nested_key in _nested_keys(nested)
        }
    if isinstance(value, list):
        return {nested_key for nested in value for nested_key in _nested_keys(nested)}
    return set()


def _safe_private_markers(output_root: Path) -> tuple[str, ...]:
    candidates = (
        str(REPOSITORY_ROOT.resolve()),
        str(Path.home().resolve()),
        str(output_root.resolve()),
    )
    return tuple(
        marker.lower()
        for candidate in candidates
        for marker in (candidate, candidate.replace("\\", "\\\\"))
        if marker
    ) + (".codex",)


def _assert_safe_text(text: str, output_root: Path) -> None:
    lowered = text.lower()
    for marker in _SECRET_MARKERS:
        if marker.lower() in lowered:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for marker in _safe_private_markers(output_root):
        if marker in lowered:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)


def _assert_no_forbidden_keys(payload: dict[str, Any]) -> None:
    keys = {key.lower() for key in _nested_keys(payload)}
    if keys & (_PERSISTENCE_KEYS | _RAW_CAPTURE_KEYS):
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)


def _validate_current_analysis_pair(output_root: Path, stem: str) -> None:
    markdown = _read_lf_text(output_root / f"{stem}.md")
    json_text = _read_lf_text(output_root / f"{stem}.json")
    try:
        payload = cast(dict[str, Any], json.loads(json_text))
    except (TypeError, ValueError):
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE) from None
    if payload.get("schema_version") != "3c.3" or payload.get("markdown") != markdown:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    provider_metadata = cast(dict[str, Any], payload.get("provider_metadata", {}))
    competitor_summary = cast(dict[str, Any], payload.get("competitor_summary", {}))
    if provider_metadata.get("provider") != "mock":
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    if provider_metadata.get("mode") != "offline":
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    if competitor_summary.get("provider") != "mock":
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)

    normalized_inputs = cast(dict[str, Any], payload.get("normalized_inputs", {}))
    competitors = cast(list[dict[str, Any]], normalized_inputs.get("competitors", []))
    feedback = cast(list[dict[str, Any]], normalized_inputs.get("player_feedback", []))
    evidence_ids = {str(item.get("evidence_id")) for item in [*competitors, *feedback]}
    if not evidence_ids or "None" in evidence_ids:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    audit_rows = cast(list[dict[str, Any]], payload.get("evidence_audit", []))
    source_rows = cast(list[dict[str, Any]], payload.get("source_register", []))
    if not audit_rows or not source_rows:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for row in audit_rows:
        resolved_ids = {str(item) for item in row.get("resolved_evidence_ids", [])}
        if not resolved_ids or not resolved_ids <= evidence_ids:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for row in source_rows:
        resolved_ids = {str(item) for item in row.get("evidence_ids", [])}
        if not resolved_ids or not resolved_ids <= evidence_ids:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    _assert_no_forbidden_keys(payload)
    _assert_safe_text(markdown, output_root)
    _assert_safe_text(json_text, output_root)


def _validate_automatic_report_pair(output_root: Path) -> None:
    markdown = _read_lf_text(output_root / "automatic-report.md")
    json_text = _read_lf_text(output_root / "automatic-report.json")
    try:
        payload = cast(dict[str, Any], json.loads(json_text))
    except (TypeError, ValueError):
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE) from None
    if payload.get("schema_version") != "automatic_research_report_v1":
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    if payload.get("report_contract_version") != "general_game_report_v1":
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    if payload.get("markdown") != markdown:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    metadata = cast(dict[str, Any], payload.get("provider_metadata", {}))
    if (
        metadata.get("provider") != "mock"
        or metadata.get("mode") != "offline"
        or metadata.get("provider_call_count") != 0
    ):
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    fixture_fields = (
        metadata.get("extractor_model"),
        metadata.get("extractor_prompt_version"),
        metadata.get("synthesizer_model"),
        metadata.get("synthesizer_prompt_version"),
    )
    if not all(
        isinstance(value, str) and "fixture" in value for value in fixture_fields
    ):
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)

    sources = cast(list[dict[str, Any]], payload.get("source_records", []))
    facts = cast(list[dict[str, Any]], payload.get("structured_facts", []))
    claims = cast(list[dict[str, Any]], payload.get("report_claims", []))
    sections = cast(list[dict[str, Any]], payload.get("sections", []))
    audit = cast(list[dict[str, Any]], payload.get("claim_evidence_audit", []))
    if not sources or not facts or not claims or len(sections) != 12 or not audit:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    source_ids = {str(source.get("source_id")) for source in sources}
    fact_by_id = {str(fact.get("fact_id")): fact for fact in facts}
    claim_by_id = {str(claim.get("claim_id")): claim for claim in claims}
    if "None" in source_ids or "None" in fact_by_id or "None" in claim_by_id:
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for fact in facts:
        references = cast(list[dict[str, Any]], fact.get("source_references", []))
        if (
            not references
            or {str(reference.get("source_id")) for reference in references}
            - source_ids
        ):
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for claim_payload in claims:
        fact_ids = {str(item) for item in claim_payload.get("fact_ids", [])}
        if not fact_ids or fact_ids - fact_by_id.keys():
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for section in sections:
        section_id = section.get("section_id")
        for claim_id in cast(list[object], section.get("claim_ids", [])):
            referenced_claim = claim_by_id.get(str(claim_id))
            if (
                referenced_claim is None
                or referenced_claim.get("section_id") != section_id
            ):
                raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    for row in audit:
        audited_claim = claim_by_id.get(str(row.get("claim_id")))
        if audited_claim is None:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        resolved_fact_ids = {str(item) for item in row.get("resolved_fact_ids", [])}
        if resolved_fact_ids != {
            str(item) for item in audited_claim.get("fact_ids", [])
        }:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        resolved_source_ids = {str(item) for item in row.get("resolved_source_ids", [])}
        expected_source_ids = {
            str(reference.get("source_id"))
            for fact_id in resolved_fact_ids
            for reference in cast(
                list[dict[str, Any]], fact_by_id[fact_id].get("source_references", [])
            )
        }
        if not resolved_source_ids or resolved_source_ids != expected_source_ids:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    top_findings = {str(item) for item in payload.get("top_finding_claim_ids", [])}
    if not top_findings or top_findings - claim_by_id.keys():
        raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
    _assert_no_forbidden_keys(payload)
    _assert_safe_text(markdown, output_root)
    _assert_safe_text(json_text, output_root)


def _validate_command_result(result: ChildCommandResult, output_root: Path) -> None:
    if result.command_id not in _COMMAND_IDS:
        raise VerificationError(_CHILD_FAILURE_MESSAGE)
    if result.returncode != 0 or not result.guard_attested or result.stderr:
        raise VerificationError(_CHILD_FAILURE_MESSAGE)
    if result.command_id == "examples-list":
        required_markers: tuple[str, ...] = (
            "Available example packs:",
            "hades",
            "Hades bundled sample",
            "trails-first-chapter",
            "Trails in the Sky 1st Chapter offline example pack",
        )
        if not all(marker in result.stdout for marker in required_markers):
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        _assert_safe_text(result.stdout, output_root)
    elif result.command_id == "custom-preview":
        required_markers = (
            "Custom input review preview",
            "not analysis",
            "provider calls",
            "Recognized kind: CSV",
            "Recognized kind: TXT",
            "Records: 2",
            "Records: 4",
        )
        if not all(marker in result.stdout for marker in required_markers):
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        if "readiness score:" in result.stdout.lower():
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        _assert_safe_text(result.stdout, output_root)
    elif result.command_id == "research-report-list":
        required_markers = (
            "Available offline automatic research report examples:",
            "synthetic-foundation",
            "Synthetic checked-in fixture",
            "not live research",
        )
        if not all(marker in result.stdout for marker in required_markers):
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        _assert_safe_text(result.stdout, output_root)


def _cleanup_failed_outputs(output_root: Path) -> None:
    for name in OUTPUT_FILE_NAMES:
        path = output_root / name
        if path.is_file() or path.is_symlink():
            path.unlink()


def run_offline_cli_verification(
    output_root: Path,
    *,
    process_runner: ProcessRunner = subprocess.run,
) -> VerificationSummary:
    """Run and validate all seven isolated CLI paths with no retry."""

    resolved_output_root = _validate_external_output_root(output_root)
    command_results: list[ChildCommandResult] = []
    try:
        for command_id in _COMMAND_IDS:
            result = _run_child_process(
                command_id,
                resolved_output_root,
                process_runner=process_runner,
            )
            command_results.append(result)
            _validate_command_result(result, resolved_output_root)
        for stem in _CURRENT_ANALYSIS_STEMS:
            _validate_current_analysis_pair(resolved_output_root, stem)
        _validate_automatic_report_pair(resolved_output_root)
        output_files = tuple(sorted(resolved_output_root.iterdir()))
        if tuple(path.name for path in output_files) != tuple(
            sorted(OUTPUT_FILE_NAMES)
        ):
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        if len(command_results) != CLI_PATH_COUNT:
            raise VerificationError(_VALIDATION_FAILURE_MESSAGE)
        return VerificationSummary(
            command_results=tuple(command_results),
            output_files=output_files,
            provider_call_count=0,
        )
    except BaseException:
        _cleanup_failed_outputs(resolved_output_root)
        raise


def _build_parent_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the repository-owned fail-closed offline CLI verification."
    )
    parser.add_argument("--output-root", required=True, type=Path)
    return parser


def _build_child_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--command-id", required=True, choices=_COMMAND_IDS)
    parser.add_argument("--output-root", required=True, type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == "_child":
        child_arguments = _build_child_parser().parse_args(arguments[1:])
        return _child_main(child_arguments.command_id, child_arguments.output_root)
    try:
        parent_arguments = _build_parent_parser().parse_args(arguments)
        summary = run_offline_cli_verification(parent_arguments.output_root)
    except (OSError, VerificationError):
        print("Offline CLI verification failed safely.", file=sys.stderr)
        return 1
    print(
        f"Offline CLI verification passed: {summary.cli_path_count} CLI paths; "
        f"{len(summary.output_files)} output files; mock/fixture only; "
        f"{summary.provider_call_count} provider calls; outbound network guard active."
    )
    return 0


def _guard_probe_test_attempt(kind: str) -> tuple[int, str, str, bool]:
    """Exercise guard failure locally for tests without making an outbound call."""

    if kind == "network":

        def attempt(_argv: Sequence[str] | None) -> int:
            socket.getaddrinfo("synthetic-runtime-target.invalid", 443)
            return 0

    elif kind == "openai":

        def attempt(_argv: Sequence[str] | None) -> int:
            openai.OpenAI(api_key="synthetic-runtime-key")
            return 0

    else:
        raise ValueError("Unknown test-owned guard probe.")
    return _execute_guarded_cli(
        "examples-list",
        Path(tempfile.gettempdir()) / f"gmi-test-{UUID(int=0)}",
        cli_main=attempt,
    )


if __name__ == "__main__":
    raise SystemExit(main())
