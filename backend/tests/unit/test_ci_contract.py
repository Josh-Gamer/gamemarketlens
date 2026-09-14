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
    FRONTEND_STEPS,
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
    assert classify(["backend/src/changed.py"])["frontend"] == "all"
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
        if (
            scope["mode"] == "docs"
            or (name in EXTENSION_STEPS and scope["extension"] == "false")
            or (name in FRONTEND_STEPS and scope["frontend"] == "none")
        ):
            steps[name] = {"outcome": "skipped", "conclusion": "skipped"}
    return steps


@pytest.mark.parametrize(
    "path",
    [
        "backend/src/game_market_intel/storage/postgresql/unit_of_work.py",
        "backend/src/game_market_intel/sources/steam_store_transport.py",
        "backend/src/game_market_intel/llm/openai_provider.py",
        "backend/src/game_market_intel/ingestion/normalize.py",
        "backend/src/game_market_intel/research_reports/providers/openai_provider.py",
        "backend/src/game_market_intel/research_reports/cost_policy.py",
        "backend/src/game_market_intel/research_reports/cost_provider.py",
        "backend/alembic/versions/g18m0014_add_durable_research_cost.py",
        "backend/tests/unit/test_research_cost_policy.py",
        "backend/tests/integration/test_bff_research_cost_api.py",
    ],
)
def test_internal_backend_skips_every_frontend_step(path: str) -> None:
    paths = [path, "docs/status.md"]
    assert classify(paths) == {
        "mode": "business",
        "frontend": "none",
        "extension": "false",
    }
    required = check_steps(results(paths), "success")
    assert "backend_tests" in required and "offline_cli" in required
    assert not set(required).intersection((*FRONTEND_STEPS, *EXTENSION_STEPS))


@pytest.mark.parametrize(
    "path",
    [
        "backend/src/game_market_intel/api/bff_direct_research_http.py",
        "backend/src/game_market_intel/api/bff_application_config.py",
        "backend/src/game_market_intel/api/web_bundle.py",
        "backend/src/game_market_intel/authentication/models.py",
        "backend/src/game_market_intel/identity/models.py",
        "backend/src/game_market_intel/services/research_reports.py",
        "backend/src/game_market_intel/research_reports/models.py",
        "backend/src/game_market_intel/research_reports/export.py",
        "backend/src/game_market_intel/sources/steam_store_browser_capsule.py",
        "backend/tools/verification/ci_contract.py",
        "backend/tests/unit/test_ci_contract.py",
        "backend/tests/conftest.py",
        "backend/pyproject.toml",
        "backend/README.md",
        "backend/src/game_market_intel/storage/new-config.toml",
        "backend/src/game_market_intel/storage/../api/app.py",
        "backend/src/game_market_intel/storage//new.py",
        "backend/src/game_market_intel/storage/.hidden/../../app.py",
        r"backend\src\game_market_intel\storage\new.py",
        "backend/src/new-owner.py",
        ".github/workflows/ci.yml",
        "render.yaml",
        "frontend/src/bffWire.ts",
        "webextension/src/bridge.ts",
    ],
)
def test_shared_unknown_and_mixed_backend_keeps_frontend(path: str) -> None:
    assert classify([path])["frontend"] == "all"
    mixed = ["backend/src/game_market_intel/storage/models.py", path]
    assert classify(mixed)["frontend"] == "all"
    assert "frontend_tests" in check_steps(results(mixed), "success")


@pytest.mark.parametrize("step", [*BUSINESS_STEPS, *EXTENSION_STEPS])
def test_backend_only_gate_validates_required_and_excluded_steps(step: str) -> None:
    steps = results(["backend/src/game_market_intel/storage/models.py"])
    expected = steps[step]["outcome"]
    steps[step] = {
        "outcome": "skipped" if expected == "success" else "success",
        "conclusion": "skipped" if expected == "success" else "success",
    }
    with pytest.raises(ValueError):
        check_steps(steps, "success")
    del steps[step]
    with pytest.raises(ValueError):
        check_steps(steps, "success")


def test_none_frontend_cannot_omit_extension_node_dependency() -> None:
    steps = results(["backend/src/game_market_intel/storage/models.py"])
    steps["scope"]["outputs"]["extension"] = "true"
    with pytest.raises(ValueError):
        check_steps(steps, "success")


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
        if step["id"] in FRONTEND_STEPS:
            assert step["if"] == (
                "${{ steps.scope.outputs.mode == 'business' "
                "&& steps.scope.outputs.frontend != 'none' }}"
            )
        elif step["id"] in BUSINESS_STEPS:
            assert step["if"] == "${{ steps.scope.outputs.mode == 'business' }}"
        elif step["id"] in EXTENSION_STEPS:
            assert step["if"] == (
                "${{ steps.scope.outputs.mode == 'business' "
                "&& steps.scope.outputs.extension == 'true' }}"
            )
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
