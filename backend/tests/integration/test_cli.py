import subprocess
import sys
from pathlib import Path

from pytest import MonkeyPatch

from game_market_intel.services.projects import ProjectPersistenceService
from tools.verification.legacy_format_fixtures import seed_cli_metadata_fixture
from tools.verification.offline_isolation import build_offline_child_environment

ROOT = Path(__file__).resolve().parents[2]


def _run_cli(
    args: list[str],
    monkeypatch: MonkeyPatch,
    *,
    provider: str = "mock",
) -> subprocess.CompletedProcess[str]:
    env = build_offline_child_environment(
        ROOT,
        provider_overrides={"GMI_PROVIDER": provider},
    )

    return subprocess.run(
        [sys.executable, "-m", "game_market_intel.cli", *args],
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


def test_cli_projects_list_show_and_delete_are_display_safe(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "private storage root"
    original_feedback_path = tmp_path / "private inputs" / "player_feedback.txt"
    original_feedback_path.parent.mkdir()
    original_feedback_path.write_text(
        "Original input remains user-owned", encoding="utf-8"
    )
    project_id = seed_cli_metadata_fixture(storage_root)

    listed = _run_cli(
        ["projects", "list", "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    shown = _run_cli(
        ["projects", "show", project_id, "--project-storage-root", str(storage_root)],
        monkeypatch,
    )
    deleted = _run_cli(
        [
            "projects",
            "delete",
            project_id,
            "--project-storage-root",
            str(storage_root),
        ],
        monkeypatch,
    )

    assert listed.returncode == 0, listed.stderr
    assert project_id in listed.stdout
    assert "Custom Hades" in listed.stdout
    assert "runs 1" in listed.stdout
    assert shown.returncode == 0, shown.stderr
    assert "CLI competitor CSV input" in shown.stdout
    assert "CLI player-feedback TXT input" in shown.stdout
    assert "provider mode offline" in shown.stdout
    assert "schema 3c.3" in shown.stdout
    assert "Input review metadata:" in shown.stdout
    assert "Competitor input: CSV, 2 records" in shown.stdout
    assert "Player-feedback input: TXT, 4 records" in shown.stdout
    assert "storage_internal_reference" not in shown.stdout
    assert "inputs/competitors.csv" not in shown.stdout
    assert str(storage_root) not in listed.stdout + shown.stdout
    assert str(tmp_path) not in listed.stdout + shown.stdout
    assert deleted.returncode == 0, deleted.stderr
    assert "stored project, run and private decision-context records" in deleted.stdout
    assert "Original input files were not deleted." in deleted.stdout
    assert "Existing Markdown/JSON export files were not deleted." in deleted.stdout
    assert original_feedback_path.exists()
    assert ProjectPersistenceService(storage_root).list_projects() == ()


def test_cli_projects_require_storage_root_and_reject_unsupported_commands(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    missing_root = _run_cli(["projects", "list"], monkeypatch)
    missing_project = _run_cli(
        [
            "projects",
            "show",
            "missing-project",
            "--project-storage-root",
            str(tmp_path / "very private storage"),
        ],
        monkeypatch,
    )

    assert missing_root.returncode != 0
    assert "--project-storage-root" in missing_root.stderr
    assert str(tmp_path) not in missing_root.stderr
    assert missing_project.returncode != 0
    assert "Project 'missing-project' was not found" in missing_project.stderr
    assert str(tmp_path) not in missing_project.stderr

    for args in (
        ["projects", "run"],
        ["projects", "load"],
        ["sample"],
        ["custom"],
        ["custom-preview"],
        ["examples"],
    ):
        unsupported = _run_cli(args, monkeypatch)
        assert unsupported.returncode != 0
        assert "invalid choice" in unsupported.stderr
