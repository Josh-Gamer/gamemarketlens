"""CLI integration tests for the isolated automatic-report foundation."""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pytest import MonkeyPatch

from game_market_intel.cli import _write_research_report_result
from game_market_intel.config import AppSettings
from game_market_intel.services.research_reports import run_research_report_example

ROOT = Path(__file__).resolve().parents[2]
RESEARCH_ENV_NAMES = (
    "GMI_PROVIDER",
    "OPENAI_MODEL",
    "GMI_RESEARCH_REPORT_PROVIDER",
    "GMI_RESEARCH_REPORT_OPENAI_MODEL",
    "OPENAI_API_KEY",
    "GMI_IGDB_CLIENT_ID",
    "GMI_IGDB_CLIENT_SECRET",
)


def _offline_settings() -> AppSettings:
    return AppSettings.model_validate(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        }
    )


def _run_cli(
    args: list[str],
    *,
    env_updates: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    for name in RESEARCH_ENV_NAMES:
        env.pop(name, None)
    env["PYTHONPATH"] = str(ROOT / "src")
    if env_updates:
        env.update(env_updates)
    return subprocess.run(
        [sys.executable, "-m", "game_market_intel.cli", *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_research_report_list_is_offline_and_provider_independent() -> None:
    completed = _run_cli(
        ["research-report", "list"],
        env_updates={"GMI_PROVIDER": "openai"},
    )

    assert completed.returncode == 0
    assert "synthetic-foundation" in completed.stdout
    assert "Synthetic checked-in fixture" in completed.stdout
    assert "not live research" in completed.stdout
    assert completed.stderr == ""


def test_research_report_run_writes_one_valid_pair_without_persistence(
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "nested" / "automatic.md"
    json_out = tmp_path / "nested" / "automatic.json"
    completed = _run_cli(
        [
            "research-report",
            "run",
            "synthetic-foundation",
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        env_updates={
            "GMI_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
        },
    )

    assert completed.returncode == 0
    assert "current-response Markdown report" in completed.stdout
    assert "No report history or project record was created" in completed.stdout
    assert completed.stderr == ""
    markdown = markdown_out.read_text(encoding="utf-8")
    json_text = json_out.read_text(encoding="utf-8")
    payload = json.loads(json_text)
    assert markdown.endswith("\n")
    assert json_text.endswith("\n")
    assert payload["schema_version"] == "automatic_research_report_v1"
    assert payload["report_contract_version"] == "general_game_report_v1"
    assert payload["markdown"] == markdown
    assert payload["provider_metadata"]["provider_call_count"] == 0
    assert set(path.name for path in tmp_path.rglob("*")) == {
        "nested",
        "automatic.md",
        "automatic.json",
    }


def test_unknown_example_and_openai_misconfiguration_leave_no_outputs(
    tmp_path: Path,
) -> None:
    markdown_out = tmp_path / "automatic.md"
    json_out = tmp_path / "automatic.json"
    common_args = [
        "--markdown-out",
        str(markdown_out),
        "--json-out",
        str(json_out),
    ]

    unknown = _run_cli(["research-report", "run", "missing-example", *common_args])
    assert unknown.returncode == 1
    assert "checked-in research packet is invalid" in unknown.stderr
    assert "missing-example" not in unknown.stderr
    assert not markdown_out.exists()
    assert not json_out.exists()

    missing_key = _run_cli(
        ["research-report", "run", "synthetic-foundation", *common_args],
        env_updates={
            "GMI_RESEARCH_REPORT_PROVIDER": "openai",
            "GMI_RESEARCH_REPORT_OPENAI_MODEL": "bounded-model",
        },
    )
    assert missing_key.returncode == 1
    assert "requires OPENAI_API_KEY" in missing_key.stderr
    assert not markdown_out.exists()
    assert not json_out.exists()


def test_cli_rejects_one_path_for_both_outputs_without_writing(tmp_path: Path) -> None:
    shared = tmp_path / "shared-output"
    completed = _run_cli(
        [
            "research-report",
            "run",
            "synthetic-foundation",
            "--markdown-out",
            str(shared),
            "--json-out",
            str(shared),
        ]
    )

    assert completed.returncode == 1
    assert "different explicit paths" in completed.stderr
    assert not shared.exists()


def test_pair_writer_rolls_back_both_existing_outputs(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    markdown_out = tmp_path / "automatic.md"
    json_out = tmp_path / "automatic.json"
    markdown_out.write_text("original markdown\n", encoding="utf-8")
    json_out.write_text("original json\n", encoding="utf-8")
    result = run_research_report_example(
        "synthetic-foundation",
        settings=_offline_settings(),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: "report-0123456789ab",
    )
    real_replace = os.replace
    installs = 0

    def fail_second_install(source: Any, destination: Any) -> None:
        nonlocal installs
        source_path = Path(source)
        destination_path = Path(destination)
        if source_path.suffix == ".tmp" and destination_path in {
            markdown_out.resolve(),
            json_out.resolve(),
        }:
            installs += 1
            if installs == 2:
                raise OSError("synthetic pair-install failure")
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", fail_second_install)

    with pytest.raises(RuntimeError, match="atomically write"):
        _write_research_report_result(result, markdown_out, json_out)

    assert markdown_out.read_text(encoding="utf-8") == "original markdown\n"
    assert json_out.read_text(encoding="utf-8") == "original json\n"
    assert list(tmp_path.glob("*.tmp")) == []
    assert list(tmp_path.glob("*.backup")) == []


def test_existing_cli_report_schema_remains_3c3(tmp_path: Path) -> None:
    markdown_out = tmp_path / "sample.md"
    json_out = tmp_path / "sample.json"
    completed = _run_cli(
        [
            "sample",
            "--markdown-out",
            str(markdown_out),
            "--json-out",
            str(json_out),
        ],
        env_updates={"GMI_PROVIDER": "mock"},
    )

    assert completed.returncode == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "3c.3"
    assert "report_contract_version" not in payload
