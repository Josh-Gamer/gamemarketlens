"""Integration contract for the repository-owned offline CLI verifier."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pytest
from pytest import CaptureFixture, MonkeyPatch

from tools.verification import offline_cli_smoke
from tools.verification.offline_cli_smoke import (
    BACKEND_ROOT,
    CLI_PATH_COUNT,
    OUTPUT_FILE_NAMES,
    REPOSITORY_ROOT,
    ChildCommandResult,
    ProcessRunner,
    VerificationError,
    VerificationSummary,
    _execute_guarded_cli,
    _guard_probe_test_attempt,
    run_offline_cli_verification,
)
from tools.verification.offline_isolation import (
    HOSTILE_SYNTHETIC_PROVIDER_ENV,
    PROVIDER_ENV_NAMES,
    build_offline_child_environment,
)


def _external_output_root(tmp_path: Path) -> Path:
    return tmp_path / f"gmi-offline-cli-{uuid4()}"


def _load_json(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def test_provider_environment_authority_is_exact_and_immutable() -> None:
    assert PROVIDER_ENV_NAMES == (
        "GMI_PROVIDER",
        "OPENAI_MODEL",
        "GMI_RESEARCH_REPORT_PROVIDER",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL",
        "OPENAI_API_KEY",
        "GMI_IGDB_CLIENT_ID",
        "GMI_IGDB_CLIENT_SECRET",
    )
    assert isinstance(PROVIDER_ENV_NAMES, tuple)
    hostile_mapping = cast(Any, HOSTILE_SYNTHETIC_PROVIDER_ENV)
    with pytest.raises(TypeError):
        hostile_mapping["OPENAI_API_KEY"] = "replacement"


def test_child_environment_scrubs_hostile_and_additional_provider_names() -> None:
    hostile_environment = {
        **HOSTILE_SYNTHETIC_PROVIDER_ENV,
        "gmi_additional_synthetic": "synthetic-extra",
        "OpenAI_Additional_Synthetic": "synthetic-extra",
        "PYTHONPATH": "synthetic-python-path",
        "pythonhome": "synthetic-python-home",
        "HTTPS_PROXY": "http://synthetic.invalid:1",
        "UNRELATED_TEST_SENTINEL": "preserved",
    }
    before = hostile_environment.copy()

    child_environment = build_offline_child_environment(
        BACKEND_ROOT,
        base_environment=hostile_environment,
    )

    assert hostile_environment == before
    assert child_environment["GMI_PROVIDER"] == "mock"
    assert child_environment["GMI_RESEARCH_REPORT_PROVIDER"] == "mock"
    assert child_environment["PYTHONPATH"] == str(BACKEND_ROOT.resolve())
    assert child_environment["UNRELATED_TEST_SENTINEL"] == "preserved"
    assert all(
        name in {"GMI_PROVIDER", "GMI_RESEARCH_REPORT_PROVIDER"}
        or not name.upper().startswith(("GMI_", "OPENAI_"))
        for name in child_environment
    )
    assert not any(name.upper() == "PYTHONHOME" for name in child_environment)
    assert not any(name.upper().endswith("_PROXY") for name in child_environment)


def test_clean_ambient_verifier_runs_exact_inventory_and_outputs(
    tmp_path: Path,
) -> None:
    output_root = _external_output_root(tmp_path)

    summary = run_offline_cli_verification(output_root)

    assert summary.cli_path_count == CLI_PATH_COUNT == 7
    assert tuple(path.name for path in summary.output_files) == tuple(
        sorted(OUTPUT_FILE_NAMES)
    )
    assert len(summary.output_files) == 8
    assert summary.provider_call_count == 0
    assert all(result.guard_attested for result in summary.command_results)
    assert all(result.returncode == 0 for result in summary.command_results)
    assert all(
        not result.working_directory.exists() for result in summary.command_results
    )
    assert all(
        not str(result.working_directory.resolve())
        .lower()
        .startswith(str(REPOSITORY_ROOT.resolve()).lower())
        for result in summary.command_results
    )

    for path in summary.output_files:
        data = path.read_bytes()
        assert data.endswith(b"\n")
        assert not data.endswith(b"\n\n")
        assert b"\r" not in data
    for stem in (
        "hades-report",
        "trails-first-chapter-report",
        "custom-report",
    ):
        markdown = (output_root / f"{stem}.md").read_text(encoding="utf-8")
        payload = _load_json(output_root / f"{stem}.json")
        assert payload["schema_version"] == "3c.3"
        assert payload["markdown"] == markdown
        assert payload["provider_metadata"]["provider"] == "mock"
        assert payload["provider_metadata"]["mode"] == "offline"
        assert payload["competitor_summary"]["provider"] == "mock"
    automatic = _load_json(output_root / "automatic-report.json")
    assert automatic["schema_version"] == "automatic_research_report_v1"
    assert automatic["report_contract_version"] == "general_game_report_v1"
    assert automatic["provider_metadata"]["provider"] == "mock"
    assert automatic["provider_metadata"]["provider_call_count"] == 0
    assert automatic["source_records"]
    assert automatic["structured_facts"]
    assert automatic["report_claims"]
    assert len(automatic["sections"]) == 12
    assert automatic["claim_evidence_audit"]
    serialized_keys = json.dumps(automatic, ensure_ascii=False).lower()
    assert "report_history" not in serialized_keys
    assert "project_record" not in serialized_keys
    assert all(not (REPOSITORY_ROOT / name).exists() for name in OUTPUT_FILE_NAMES)


def test_hostile_ambient_verifier_isolated_and_parent_environment_unchanged(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    with monkeypatch.context() as scoped:
        for name, value in HOSTILE_SYNTHETIC_PROVIDER_ENV.items():
            scoped.setenv(name, value)
        scoped.setenv("GMI_ADDITIONAL_SYNTHETIC", "synthetic-extra")
        scoped.setenv("OPENAI_ADDITIONAL_SYNTHETIC", "synthetic-extra")
        watched_names = (
            *PROVIDER_ENV_NAMES,
            "GMI_ADDITIONAL_SYNTHETIC",
            "OPENAI_ADDITIONAL_SYNTHETIC",
        )
        before = {name: os.environ.get(name) for name in watched_names}

        summary = run_offline_cli_verification(_external_output_root(tmp_path))

        after = {name: os.environ.get(name) for name in watched_names}
        assert after == before
        assert summary.cli_path_count == 7
        assert len(summary.output_files) == 8
        assert summary.provider_call_count == 0
        combined = "".join(
            path.read_text(encoding="utf-8") for path in summary.output_files
        )
        for value in (*HOSTILE_SYNTHETIC_PROVIDER_ENV.values(), "synthetic-extra"):
            assert value not in combined


def test_repository_output_root_is_rejected_without_writing() -> None:
    output_root = REPOSITORY_ROOT / f"gmi-offline-cli-{uuid4()}"

    with pytest.raises(VerificationError, match="repository-external"):
        run_offline_cli_verification(output_root)

    assert not output_root.exists()


def test_nonempty_output_root_is_rejected_without_removing_caller_file(
    tmp_path: Path,
) -> None:
    output_root = _external_output_root(tmp_path)
    output_root.mkdir()
    marker = output_root / "caller-owned.txt"
    marker.write_text("caller-owned\n", encoding="utf-8")

    with pytest.raises(VerificationError, match="empty output root"):
        run_offline_cli_verification(output_root)

    assert marker.read_text(encoding="utf-8") == "caller-owned\n"


def test_missing_guard_attestation_fails_before_a_second_command(
    tmp_path: Path,
) -> None:
    calls = 0

    def fake_runner(
        args: list[str],
        **_kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        nonlocal calls
        calls += 1
        envelope = json.dumps(
            {
                "command_id": "examples-list",
                "returncode": 0,
                "stdout": "Available example packs:",
                "stderr": "",
                "guard_attested": False,
            }
        )
        return subprocess.CompletedProcess(args, 0, stdout=envelope, stderr="")

    output_root = _external_output_root(tmp_path)
    with pytest.raises(VerificationError, match="child command failed"):
        run_offline_cli_verification(
            output_root,
            process_runner=cast(ProcessRunner, fake_runner),
        )

    assert calls == 1
    assert list(output_root.iterdir()) == []


def test_child_failure_is_not_retried_and_removes_unaccepted_outputs(
    tmp_path: Path,
) -> None:
    calls = 0
    output_root = _external_output_root(tmp_path)

    def fake_runner(
        args: list[str],
        **_kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        nonlocal calls
        calls += 1
        for name in OUTPUT_FILE_NAMES:
            (output_root / name).write_text("unaccepted\n", encoding="utf-8")
        envelope = json.dumps(
            {
                "command_id": "examples-list",
                "returncode": 1,
                "stdout": "",
                "stderr": "synthetic child failure",
                "guard_attested": True,
            }
        )
        return subprocess.CompletedProcess(args, 1, stdout=envelope, stderr="")

    with pytest.raises(VerificationError, match="child command failed"):
        run_offline_cli_verification(
            output_root,
            process_runner=cast(ProcessRunner, fake_runner),
        )

    assert calls == 1
    assert list(output_root.iterdir()) == []


@pytest.mark.parametrize("kind", ("network", "openai"))
def test_runtime_provider_or_network_attempt_is_blocked_without_disclosure(
    kind: str,
) -> None:
    returncode, stdout, stderr, guard_attested = _guard_probe_test_attempt(kind)

    assert returncode != 0
    assert stdout == ""
    assert stderr == "Offline CLI verification child was blocked safely."
    assert guard_attested is True
    assert "synthetic-runtime-target" not in stderr
    assert "synthetic-runtime-key" not in stderr
    assert str(REPOSITORY_ROOT) not in stderr


def test_verifier_refuses_to_run_when_guard_installation_is_disabled() -> None:
    returncode, stdout, stderr, guard_attested = _execute_guarded_cli(
        "examples-list",
        Path.cwd(),
        install_guards=False,
    )

    assert returncode != 0
    assert stdout == ""
    assert stderr == "Offline CLI verification child was blocked safely."
    assert guard_attested is False


def test_public_summary_is_bounded_and_contains_no_private_path(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    capsys: CaptureFixture[str],
) -> None:
    output_root = _external_output_root(tmp_path)
    summary = VerificationSummary(
        command_results=tuple(
            ChildCommandResult(
                command_id=f"synthetic-{index}",
                returncode=0,
                stdout="",
                stderr="",
                guard_attested=True,
                working_directory=tmp_path,
            )
            for index in range(7)
        ),
        output_files=tuple(Path(name) for name in OUTPUT_FILE_NAMES),
        provider_call_count=0,
    )
    monkeypatch.setattr(
        offline_cli_smoke,
        "run_offline_cli_verification",
        lambda _output_root: summary,
    )

    assert offline_cli_smoke.main(["--output-root", str(output_root)]) == 0
    captured = capsys.readouterr()

    assert captured.err == ""
    assert "7 CLI paths" in captured.out
    assert "8 output files" in captured.out
    assert "mock/fixture only" in captured.out
    assert "0 provider calls" in captured.out
    assert "outbound network guard active" in captured.out
    assert str(output_root) not in captured.out
    assert str(Path.home()) not in captured.out
    assert ".codex" not in captured.out.lower()


def test_public_entrypoint_returns_nonzero_for_fail_closed_verification(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
    capsys: CaptureFixture[str],
) -> None:
    output_root = _external_output_root(tmp_path)

    def fail_verification(_output_root: Path) -> VerificationSummary:
        raise VerificationError("synthetic private detail must not escape")

    monkeypatch.setattr(
        offline_cli_smoke,
        "run_offline_cli_verification",
        fail_verification,
    )

    assert offline_cli_smoke.main(["--output-root", str(output_root)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Offline CLI verification failed safely.\n"
    assert "synthetic private detail" not in captured.err
    assert str(output_root) not in captured.err
