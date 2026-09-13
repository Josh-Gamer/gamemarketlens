"""Deployment eligibility must not be inferred from skipped or partial checks."""

from __future__ import annotations

import json
import re
import subprocess
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from tools.verification.ci_contract import (
    BUSINESS_STEPS,
    DOCUMENT_PATHS,
    EXTENSION_STEPS,
    changed_paths,
    check_steps,
    classify,
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("paths", "mode"),
    [
        (["PROJECT_HANDOFF.md", "docs/history/milestone_history.md"], "docs"),
        (["README.md", "AGENTS.md", "docs/nested/note.md"], "docs"),
        (["backend/src/game_market_intel/api/render_entry.py"], "business"),
        (["frontend/src/App.tsx"], "business"),
        (["backend/README.md"], "business"),
        (["frontend/package-lock.json"], "business"),
        (["webextension/package-lock.json"], "business"),
        (["backend/pyproject.toml"], "business"),
        (["render.yaml"], "business"),
        ([".github/workflows/ci.yml"], "business"),
        (["docs/note.md", "backend/src/changed.py"], "business"),
        (["unknown.md"], "business"),
        (["docs-extra/file.md"], "business"),
        ([], "business"),
        (None, "business"),
    ],
)
def test_path_exclusions(paths: list[str] | None, mode: str) -> None:
    assert classify(paths)["mode"] == mode


def test_narrow_frontend_groups_and_unknown_fallback() -> None:
    assert classify(["frontend/src/reportWorkflow.tsx"])["frontend"] == "reports"
    assert classify(["frontend/src/manualIntake.ts"])["frontend"] == "legacy"
    assert classify(["frontend/src/api.ts"])["frontend"] == "all"
    assert classify(["frontend/vite.config.ts"])["frontend"] == "all"
    assert (
        classify(["frontend/src/reportWorkflow.tsx", "frontend/src/manualIntake.ts"])[
            "frontend"
        ]
        == "all"
    )
    assert classify(["backend/src/changed.py"])["extension"] == "false"
    assert classify(["webextension/src/popup.ts"])["extension"] == "true"
    assert classify([".github/workflows/ci.yml"])["extension"] == "true"


def results(paths: list[str] | None = None) -> dict[str, Any]:
    scope = classify(paths)
    steps: dict[str, Any] = {
        name: {"outcome": "success", "conclusion": "success"}
        for name in ("checkout", "scope", *BUSINESS_STEPS, *EXTENSION_STEPS)
    }
    steps["scope"].update(outputs=scope)
    for name in (*BUSINESS_STEPS, *EXTENSION_STEPS):
        if scope["mode"] == "docs" or (
            name in EXTENSION_STEPS and scope["extension"] == "false"
        ):
            steps[name] = {"outcome": "skipped", "conclusion": "skipped"}
    return steps


@pytest.mark.parametrize(
    "step", ["checkout", "scope", *BUSINESS_STEPS, *EXTENSION_STEPS]
)
@pytest.mark.parametrize(
    "state", ["failure", "cancelled", "skipped", "neutral", "timed_out", "missing"]
)
def test_required_work_cannot_be_laundered(step: str, state: str) -> None:
    steps = results()
    if state == "missing":
        del steps[step]
    else:
        steps[step]["outcome"] = state
        # A later conclusion/summary cannot cover a failed original outcome.
        steps[step]["conclusion"] = "success"
    with pytest.raises(ValueError):
        check_steps(steps, "success")


def test_complete_success_docs_exception_and_cancelled_job() -> None:
    assert "bundle" in check_steps(results(), "success")
    assert check_steps(results(["docs/status.md"]), "success") == ["checkout", "scope"]
    backend = check_steps(results(["backend/src/changed.py"]), "success")
    assert "backend_tests" in backend and "extension_tests" not in backend
    for status in ("failure", "cancelled", "skipped", ""):
        with pytest.raises(ValueError):
            check_steps(results(), status)
    tampered = deepcopy(results(["docs/status.md"]))
    tampered["scope"]["outputs"]["frontend"] = "all"
    with pytest.raises(ValueError):
        check_steps(tampered, "success")


def test_workflow_and_render_have_one_matching_gate_contract() -> None:
    workflow = json.loads(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    )
    render = json.loads((ROOT / "render.yaml").read_text(encoding="utf-8"))
    assert workflow["on"] == {"push": {"branches": ["main"]}, "workflow_dispatch": {}}
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"verify"}
    job = workflow["jobs"]["verify"]
    assert job["runs-on"] == "ubuntu-24.04"
    assert job["timeout-minutes"] == 45
    assert "if" not in job and "continue-on-error" not in job
    steps = job["steps"]
    assert [s["id"] for s in steps] == [
        "checkout",
        "scope",
        *BUSINESS_STEPS,
        *EXTENSION_STEPS,
        "gate",
    ]
    assert steps[0]["with"] == {"fetch-depth": 0, "persist-credentials": False}
    assert steps[-1]["if"] == "${{ always() }}"
    for step in steps:
        assert "continue-on-error" not in step
        assert "|| true" not in step.get("run", "")
        if "uses" in step:
            assert re.fullmatch(
                r"actions/(checkout|setup-python|setup-node)@[0-9a-f]{40}", step["uses"]
            )
    service = render["services"][0]
    assert len(render["services"]) == 1
    assert service["autoDeployTrigger"] in {"off", "checksPass"}
    assert service["buildFilter"] == {"ignoredPaths": list(DOCUMENT_PATHS)}
    assert service["plan"] == "free" and service["branch"] == "main"
    assert {v["key"]: v["value"] for v in service["envVars"]}[
        "GMI_BFF_MODE"
    ] == "disabled"


def test_complete_push_detects_prior_commit_deletion_and_rename(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=CI Fixture",
                "-c",
                "user.email=ci@example.test",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=tmp_path,
            text=True,
            encoding="utf-8",
            timeout=30,
        ).strip()

    git("init", "--quiet")
    (tmp_path / "backend").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "backend/old.py").write_text("old", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "base")
    before = git("rev-parse", "HEAD")
    (tmp_path / "backend/old.py").rename(tmp_path / "docs/renamed.md")
    (tmp_path / "backend/new.py").write_text("new", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "business rename and addition")
    for i in range(350):
        (tmp_path / f"docs/note-{i}.md").write_text("docs", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "documents after business")
    paths = changed_paths(tmp_path, before, git("rev-parse", "HEAD"))
    assert len(paths) == 353
    assert {"backend/old.py", "docs/renamed.md", "backend/new.py"} <= set(paths)
    assert classify(paths)["mode"] == "business"
    with pytest.raises(ValueError):
        changed_paths(tmp_path, "not-a-sha", git("rev-parse", "HEAD"))
