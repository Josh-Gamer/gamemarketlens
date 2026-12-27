"""Deployment eligibility must not be inferred from skipped or partial checks."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable
from copy import deepcopy
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest

from tools.verification.ci_contract import (
    BACKEND_STEPS,
    BUSINESS_STEPS,
    DOCUMENT_PATHS,
    EXTENSION_STEPS,
    FRONTEND_STEPS,
    changed_paths,
    check_public_push,
    check_steps,
    classify,
    job_scope,
    main,
    verify_jobs,
)
from tools.verification.publication_screen import findings, screen

ROOT = Path(__file__).resolve().parents[3]
REVIEWED_BACKEND_PATHS = (
    "backend/README.md",
    "backend/tools/verification/research_cost_luna.py",
    "backend/tools/verification/research_cost_luna_sdk.py",
)
ADDITIONAL_BACKEND_PATHS = (
    "backend/src/game_market_intel/account_export.py",
    "backend/src/game_market_intel/account_export_bundle.py",
    "backend/tools/account_export.py",
    "backend/src/game_market_intel/api/bff_direct_research_http.py",
    "backend/src/game_market_intel/api/bff_application_config.py",
    "backend/src/game_market_intel/authentication/models.py",
    "backend/src/game_market_intel/identity/models.py",
    "backend/src/game_market_intel/services/research_reports.py",
    "backend/src/game_market_intel/research_reports/models.py",
    "backend/src/game_market_intel/research_reports/export.py",
    "backend/tests/conftest.py",
    "backend/pyproject.toml",
    "backend/tools/verification/research_cost_future.py",
    "backend/tools/verification/research_cost_luna_extra.py",
    "backend/tools/verification/research_cost_luna.py.backup",
    "backend/tools/verification/research_cost_luna/child.py",
    "backend/tools/verification/postgresql_foundation.py",
    "backend/tools/unreviewed.py",
    "backend/README.md/child.py",
    "backend/src/game_market_intel/storage/new-config.toml",
    "backend/src/new-owner.py",
)
# Native Git verified the actual 8312366 -> 36de8ca material diff.
# This remains classifier input, not a rerun or reinterpretation of historical CI.
G18M1_MATERIAL_PATHS = (
    "README.md",
    "backend/README.md",
    "backend/src/game_market_intel/research_reports/cost_policy.py",
    "backend/src/game_market_intel/research_reports/cost_provider.py",
    "backend/src/game_market_intel/storage/postgresql/research_cost.py",
    "backend/tests/unit/test_research_cost_luna.py",
    "backend/tools/verification/research_cost_luna.py",
    "backend/tools/verification/research_cost_luna_sdk.py",
    "docs/architecture.md",
    "docs/phase_6g_g18m_1_luna_cost.md",
)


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
    # Retired paths (including deletions) retain the complete frontend gate.
    assert classify(["frontend/src/manualIntake.ts"])["frontend"] == "all"
    assert classify(["frontend/legacy.html"])["frontend"] == "all"
    assert classify(["frontend/src/api.ts"])["frontend"] == "all"
    assert classify(["frontend/vite.config.ts"])["frontend"] == "all"
    assert (
        classify(["frontend/src/reportWorkflow.tsx", "frontend/src/manualIntake.ts"])[
            "frontend"
        ]
        == "all"
    )
    assert classify(["backend/src/changed.py"])["frontend"] == "none"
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
        *REVIEWED_BACKEND_PATHS,
        *ADDITIONAL_BACKEND_PATHS,
    ],
)
def test_backend_owned_paths_skip_every_frontend_step(path: str) -> None:
    paths = [path, "docs/status.md"]
    assert (
        classify([path])
        == classify(paths)
        == {
            "mode": "business",
            "frontend": "none",
            "extension": "false",
        }
    )
    required = check_steps(results(paths), "success")
    assert required == ["checkout", "scope", *BACKEND_STEPS]
    assert not set(required).intersection((*FRONTEND_STEPS, *EXTENSION_STEPS))


@pytest.mark.parametrize(
    "reviewed",
    [
        list(group)
        for size in range(1, len(REVIEWED_BACKEND_PATHS) + 1)
        for group in combinations(REVIEWED_BACKEND_PATHS, size)
    ],
)
def test_reviewed_metadata_verifier_combinations_keep_backend_ci(
    reviewed: list[str],
) -> None:
    paths = [
        *reviewed,
        "backend/src/game_market_intel/storage/postgresql/research_cost.py",
        "backend/tests/unit/test_research_cost_luna.py",
        "README.md",
        "docs/architecture.md",
    ]
    expected = {"mode": "business", "frontend": "none", "extension": "false"}
    assert classify(reviewed) == classify(paths) == expected
    assert check_steps(results(paths), "success") == [
        "checkout",
        "scope",
        *BACKEND_STEPS,
    ]


def test_r41_manifest_keeps_backend_gates_without_frontend() -> None:
    # Native Git verified 7455473 -> 9deee5a; actual historical CI stays all.
    paths = [
        "PROJECT_HANDOFF.md",
        "backend/src/game_market_intel/account_export.py",
        "backend/src/game_market_intel/account_export_bundle.py",
        "backend/tests/unit/test_account_export.py",
        "backend/tests/unit/test_account_export_files.py",
        "backend/tools/account_export.py",
        "docs/r4_owner_data_export.md",
    ]
    assert classify(paths) == {
        "mode": "business",
        "frontend": "none",
        "extension": "false",
    }
    assert check_steps(results(paths), "success") == [
        "checkout",
        "scope",
        *BACKEND_STEPS,
    ]


def test_combined_backend_owners_keep_backend_gates() -> None:
    paths = [*ADDITIONAL_BACKEND_PATHS, *G18M1_MATERIAL_PATHS]
    assert classify(paths) == {
        "mode": "business",
        "frontend": "none",
        "extension": "false",
    }
    assert check_steps(results(paths), "success") == [
        "checkout",
        "scope",
        *BACKEND_STEPS,
    ]
    for browser_owner in (
        "backend/src/game_market_intel/api/web_bundle.py",
        "backend/tests/unit/test_web_bundle.py",
        "backend/src/game_market_intel/sources/steam_store_browser_capsule.py",
        "backend/tools/verification/ci_contract.py",
        "backend/tests/unit/test_ci_contract.py",
    ):
        mixed = [*paths, browser_owner]
        assert classify(mixed)["frontend"] == "all"
        assert set(FRONTEND_STEPS).issubset(check_steps(results(mixed), "success"))


def test_historical_g18m1_manifest_retains_backend_scope() -> None:
    assert len(G18M1_MATERIAL_PATHS) == len(set(G18M1_MATERIAL_PATHS)) == 10
    assert classify(G18M1_MATERIAL_PATHS) == {
        "mode": "business",
        "frontend": "none",
        "extension": "false",
    }
    assert check_steps(results(list(G18M1_MATERIAL_PATHS)), "success") == [
        "checkout",
        "scope",
        *BACKEND_STEPS,
    ]


@pytest.mark.parametrize(
    "path",
    [
        "backend/src/game_market_intel/api/web_bundle.py",
        "backend/tests/unit/test_web_bundle.py",
        "backend/src/game_market_intel/sources/steam_store_browser_capsule.py",
        "backend/tools/verification/ci_contract.py",
        "backend/tests/unit/test_ci_contract.py",
        "backend/./README.md",
        "./backend/README.md",
        "backend//README.md",
        "backend/tools/verification/../research_cost_luna.py",
        "backend/tools/verification//research_cost_luna_sdk.py",
        "backend/tools/verification/./research_cost_luna.py",
        "/backend/tools/verification/research_cost_luna.py",
        "frontend/src/reportWorkflow.tsx",
        "frontend/src/manualIntake.ts",
        "frontend/package.json",
        "frontend/package-lock.json",
        "frontend/vite.config.ts",
        "frontend/tsconfig.json",
        "unknown.md",
        "backend/src/game_market_intel/storage/../api/app.py",
        "backend/src/game_market_intel/storage//new.py",
        "backend/src/game_market_intel/storage/.hidden/../../app.py",
        r"backend\src\game_market_intel\storage\new.py",
        ".github/workflows/ci.yml",
        "render.yaml",
        "frontend/src/bffWire.ts",
        "webextension/src/bridge.ts",
    ],
)
def test_shared_unknown_and_mixed_backend_keeps_frontend(path: str) -> None:
    single_group = {
        "frontend/src/reportWorkflow.tsx": "reports",
        "frontend/src/manualIntake.ts": "all",
    }.get(path, "all")
    assert classify([path])["frontend"] == single_group
    mixed = ["backend/src/game_market_intel/storage/models.py", path]
    manifest = [*G18M1_MATERIAL_PATHS, path]
    assert classify(mixed)["frontend"] == "all"
    assert classify(manifest) == classify(mixed)
    assert "frontend_tests" in check_steps(results(mixed), "success")
    assert "frontend_tests" in check_steps(results(manifest), "success")


@pytest.mark.parametrize("step", [*BUSINESS_STEPS, *EXTENSION_STEPS])
def test_backend_only_gate_validates_required_and_excluded_steps(step: str) -> None:
    steps = results(list(G18M1_MATERIAL_PATHS))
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


@pytest.mark.parametrize("step", BACKEND_STEPS)
@pytest.mark.parametrize("field", ["outcome", "conclusion"])
@pytest.mark.parametrize(
    "state", ["failure", "cancelled", "skipped", "neutral", "timed_out"]
)
def test_reviewed_backend_requires_both_success_fields(
    step: str, field: str, state: str
) -> None:
    steps = results(list(G18M1_MATERIAL_PATHS))
    steps[step][field] = state
    with pytest.raises(ValueError):
        check_steps(steps, "success")


@pytest.mark.parametrize("step", [*FRONTEND_STEPS, *EXTENSION_STEPS])
@pytest.mark.parametrize("field", ["outcome", "conclusion"])
@pytest.mark.parametrize("state", ["success", "failure", "cancelled"])
def test_reviewed_backend_exclusions_require_both_skip_fields(
    step: str, field: str, state: str
) -> None:
    steps = results(list(G18M1_MATERIAL_PATHS))
    steps[step][field] = state
    with pytest.raises(ValueError):
        check_steps(steps, "success")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("mode", "unexpected"),
        ("mode", None),
        ("frontend", "all"),
        ("frontend", "reports"),
        ("frontend", "unexpected"),
        ("extension", "true"),
        ("extension", False),
    ],
)
def test_reviewed_backend_rejects_inconsistent_scope(field: str, value: object) -> None:
    steps = results(list(G18M1_MATERIAL_PATHS))
    steps["scope"]["outputs"][field] = value
    with pytest.raises(ValueError):
        check_steps(steps, "success")


def test_retired_legacy_scope_is_rejected() -> None:
    steps = results(["frontend/package.json"])
    steps["scope"]["outputs"]["frontend"] = "legacy"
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
    assert set(BACKEND_STEPS).issubset(backend) and "extension_tests" not in backend
    for status in ("failure", "cancelled", "skipped", ""):
        with pytest.raises(ValueError):
            check_steps(results(), status)
    tampered = deepcopy(results(["docs/status.md"]))
    tampered["scope"]["outputs"]["frontend"] = "all"
    with pytest.raises(ValueError):
        check_steps(tampered, "success")


@pytest.mark.parametrize("domain", ["backend", "frontend"])
@pytest.mark.parametrize(
    "paths",
    [None, ["docs/note.md"], ["backend/tool.py"], ["frontend/src/reportWorkflow.tsx"]],
)
def test_domain_gate_uses_only_its_own_real_steps(
    domain: str, paths: list[str] | None
) -> None:
    owned = (
        BACKEND_STEPS if domain == "backend" else (*FRONTEND_STEPS, *EXTENSION_STEPS)
    )
    complete = results(paths)
    steps = {name: complete[name] for name in ("checkout", "scope", *owned)}
    check_steps(steps, "success", domain)
    del steps[owned[-1]]
    with pytest.raises(ValueError, match="missing result"):
        check_steps(steps, "success", domain)


def test_green_backend_can_be_reused_for_full_frontend_after_scoped_push() -> None:
    base = classify(["backend/tool.py"])
    assert base == {"mode": "business", "frontend": "none", "extension": "false"}
    assert job_scope(base, "backend", 2) == job_scope(base, "frontend", 1) == base
    expanded = job_scope(base, "frontend", 2)
    assert expanded == classify(None)
    steps = results()
    steps["scope"]["outputs"] = expanded
    required = check_steps(steps, "success", "frontend")
    assert "protected_build" in required and "extension_tests" in required
    steps["bundle"] = {"outcome": "skipped", "conclusion": "skipped"}
    with pytest.raises(ValueError, match="bundle"):
        check_steps(steps, "success", "frontend")
    docs = classify(["docs/note.md"])
    assert job_scope(docs, "frontend", 2) == docs
    assert (
        job_scope(classify(["frontend/src/reportWorkflow.tsx"]), "frontend", 2)
        == expanded
    )
    with pytest.raises(ValueError):
        job_scope(base, "backend", 0)


def test_frontend_supplement_receipt_matches_saved_backend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sha = "a" * 40
    base = classify(["backend/tool.py"])
    monkeypatch.setattr(sys, "argv", ["ci_contract", "gate"])
    monkeypatch.setenv("GITHUB_SHA", sha)
    monkeypatch.setenv("CI_JOB_STATUS", "success")
    jobs: dict[str, object] = {
        "preflight": {
            "result": "success",
            "outputs": {"verified": "true", "head": sha, "mode": base["mode"]},
        }
    }
    for domain, attempt in (("backend", 1), ("frontend", 2)):
        steps = results(["backend/tool.py"] if domain == "backend" else None)
        selected = job_scope(base, domain, attempt)
        selected.update(
            base_frontend=base["frontend"], base_extension=base["extension"]
        )
        steps["scope"]["outputs"] = selected
        destination = tmp_path / domain
        monkeypatch.setenv("CI_DOMAIN", domain)
        monkeypatch.setenv("CI_STEPS_JSON", json.dumps(steps))
        monkeypatch.setenv("GITHUB_OUTPUT", str(destination))
        main()
        proof = destination.read_text(encoding="utf-8").strip().removeprefix("proof=")
        jobs[domain] = {"result": "success", "outputs": {"proof": proof}}
    verify_jobs(jobs, sha)


def test_same_run_retry_requires_both_domains_and_one_exact_scope() -> None:
    # A missing sibling check invalidates the whole run.
    sha = "a" * 40
    proof = sha + ":business:all:true"
    good = {"result": "success", "outputs": {"proof": proof}}
    preflight = {
        "result": "success",
        "outputs": {"verified": "false", "head": sha, "mode": "business"},
    }
    verify_jobs({"preflight": preflight, "backend": good, "frontend": good}, sha)
    scoped = {"result": "success", "outputs": {"proof": sha + ":business:none:false"}}
    with pytest.raises(ValueError, match="full regression"):
        verify_jobs(
            {"preflight": preflight, "backend": scoped, "frontend": scoped}, sha
        )
    for invalid in (
        {},
        {"result": "skipped", "outputs": {"proof": proof}},
        {"result": "cancelled", "outputs": {"proof": proof}},
        {"result": "failure", "outputs": {"proof": proof}},
        {"result": "success", "outputs": {}},
        {"result": "success", "outputs": {"proof": "b" * 40 + ":business:all:true"}},
        {"result": "success", "outputs": {"proof": sha + ":docs:none:false"}},
    ):
        with pytest.raises(ValueError):
            verify_jobs(
                {"preflight": preflight, "backend": good, "frontend": invalid}, sha
            )
        with pytest.raises(ValueError):
            verify_jobs(
                {"preflight": preflight, "backend": invalid, "frontend": good}, sha
            )


@pytest.mark.parametrize(
    ("event", "mode", "matrix"),
    [
        ("push", "business", "[0, 1, 1]"),
        ("push", "business", "[0]"),
        ("push", "business", "[1, 0]"),
        ("push", "business", "[false, true]"),
        ("push", "business", None),
        ("workflow_dispatch", "business", "[0, 1]"),
        ("push", "docs", "[0]"),
        ("push", "docs", "[]"),
    ],
)
def test_final_checks_preflight_matrix_before_merged_receipts(
    event: str, mode: str, matrix: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    sha = "a" * 40
    scope = "docs:none:false" if mode == "docs" else "business:all:true"
    good = {"result": "success", "outputs": {"proof": f"{sha}:{scope}"}}
    schedule = {"head": sha, "verified": "true", "mode": mode}
    if matrix is not None:
        schedule["groups"] = matrix
    needs = {
        "preflight": {"result": "success", "outputs": schedule},
        "backend": good,
        "frontend": good,
        "backend_peer": {"result": "skipped"},
    }
    monkeypatch.setattr(sys, "argv", ["ci_contract", "verify-jobs"])
    monkeypatch.setenv("GITHUB_SHA", sha)
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    monkeypatch.delenv("CI_PYTEST_PARTITION", raising=False)
    monkeypatch.delenv("CI_PYTEST_INDEX", raising=False)
    expected = "serial" if event == "workflow_dispatch" else ""
    monkeypatch.setenv("CI_PYTEST_EXPECTED_GROUPS", expected)
    monkeypatch.setenv("CI_NEEDS_JSON", json.dumps(needs))
    if mode == "docs" and matrix == "[]":
        main()
    else:
        with pytest.raises(ValueError, match="pytest matrix"):
            main()


def test_each_pytest_group_requires_all_prior_steps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = (
        "checkout",
        "python",
        "node",
        "backend_install",
        "versions",
        "backend_tests",
    )
    steps = {n: {"outcome": "success", "conclusion": "success"} for n in names}
    monkeypatch.setattr(sys, "argv", ["ci_contract", "pytest-gate"])
    monkeypatch.setenv("CI_JOB_STATUS", "success")
    monkeypatch.setenv("CI_STEPS_JSON", json.dumps(steps))
    main()
    for name in names:
        for field, value in (("outcome", "failure"), ("conclusion", "skipped")):
            broken = deepcopy(steps)
            broken[name][field] = value
            monkeypatch.setenv("CI_STEPS_JSON", json.dumps(broken))
            with pytest.raises(ValueError, match=name):
                main()
        missing = steps.copy()
        del missing[name]
        with pytest.raises(ValueError, match=name):
            check_steps(missing, "success", "pytest")
    with pytest.raises(ValueError):
        check_steps(steps, "cancelled", "pytest")


def test_backend_runtime_pins_match_ci_constraints() -> None:
    with (ROOT / "backend/pyproject.toml").open("rb") as source:
        runtime = tomllib.load(source)["project"]["dependencies"]
    lock = ROOT / ".github/ci-pytest-constraints.txt"
    constraints = lock.read_text(encoding="utf-8").splitlines()

    def pin(entries: list[str], name: str) -> str:
        prefix = name + "=="
        (version,) = [
            item.removeprefix(prefix) for item in entries if item.startswith(prefix)
        ]
        assert re.fullmatch(r"\d+(?:\.\d+)+", version)
        return version

    for name in ("fastapi", "starlette", "httpx", "SQLAlchemy", "openai"):
        assert pin(runtime, name) == pin(constraints, name)
    driver = pin(runtime, "psycopg[binary]")
    assert driver == pin(constraints, "psycopg") == pin(constraints, "psycopg-binary")


def test_workflow_and_render_have_one_matching_gate_contract() -> None:
    # The final check is still the deployment contract.
    assert DOCUMENT_PATHS == (
        "AGENTS.md",
        "PROJECT_HANDOFF.md",
        "PROJECT_PHASE_CONTEXT.md",
        "README.md",
        "docs/**",
    )
    assert classify([*DOCUMENT_PATHS[:-1], "docs/nested/note.md"]) == {
        "mode": "docs",
        "frontend": "none",
        "extension": "false",
    }
    assert BACKEND_STEPS == (
        "python",
        "node",
        "backend_install",
        "versions",
        "independent_collection",
        "ruff_format",
        "ruff_check",
        "mypy",
        "offline_cli",
    )
    assert FRONTEND_STEPS == (
        "web_python",
        "bundle_install",
        "build_node",
        "frontend_install",
        "frontend_typecheck",
        "frontend_tests",
        "protected_build",
        "bundle",
    )
    workflow = json.loads(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    )
    render = json.loads((ROOT / "render.yaml").read_text(encoding="utf-8"))
    assert set(workflow["on"]) == {"push", "workflow_dispatch"}
    assert workflow["on"]["push"] == {"branches": ["main"]}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"pytest_partition", "pytest_index", "pytest_expected_groups"}
    target = inputs["pytest_expected_groups"]
    assert target["type"] == "choice" and target["required"] is True
    assert target["options"] == ["serial", "2", "3", "4", "6", "8"]
    assert target["default"] == "2"
    for key in ("pytest_partition", "pytest_index"):
        assert inputs[key]["type"] == "string" and inputs[key]["default"] == ""
    assert workflow["concurrency"] == {
        "group": (
            "${{ github.event_name == 'workflow_dispatch' && 'gmi-ci-manual' "
            "|| 'gmi-ci' }}-${{ github.ref }}"
        ),
        "cancel-in-progress": False,
    }
    assert workflow["permissions"] == {"contents": "read"}
    jobs = workflow["jobs"]
    assert set(jobs) == {"preflight", "backend", "backend_peer", "frontend", "verify"}
    assert all(job["runs-on"] == "ubuntu-24.04" for job in jobs.values())
    guard = jobs["preflight"]
    assert guard["if"] == (
        "${{ github.event_name == 'push' || "
        "(github.repository == 'Josh-Gamer/gamemarketlens' && "
        "toJSON(github.event.repository.private) == 'false') }}"
    )
    assert guard["permissions"] == {"contents": "read", "actions": "read"}
    assert guard["steps"][1]["env"] == {"GMI_CI_ACTIONS_TOKEN": "${{ github.token }}"}
    assert guard["steps"][1]["run"].endswith("ci_predecessor")
    assert guard["steps"][0]["with"]["fetch-depth"] == 0
    assert guard["steps"][-1]["run"].endswith("ci_contract scope")
    assert guard["outputs"]["mode"] == "${{ steps.scope.outputs.mode }}"
    assert guard["outputs"]["groups"] == "${{ steps.scope.outputs.groups }}"
    assert guard["steps"][-1]["env"] == {
        "CI_PREDECESSOR_VERIFIED": "${{ steps.history.outputs.verified }}",
        "CI_PYTEST_EXPECTED_GROUPS": "${{ inputs.pytest_expected_groups }}",
        "CI_PYTEST_INDEX": "${{ inputs.pytest_index }}",
        "CI_PYTEST_PARTITION": "${{ inputs.pytest_partition }}",
    }
    assert all(
        "permissions" not in job for name, job in jobs.items() if name != "preflight"
    )
    final = jobs["verify"]
    assert final["name"] == "Required offline checks"
    assert final["needs"] == ["preflight", "backend", "backend_peer", "frontend"]
    assert final["if"] == (
        "${{ always() && (github.event_name == 'push' || "
        "(github.repository == 'Josh-Gamer/gamemarketlens' && "
        "toJSON(github.event.repository.private) == 'false')) }}"
    )
    assert final["steps"][-1]["run"].endswith("ci_contract verify-jobs")
    assert final["steps"][-1]["env"] == {
        "CI_NEEDS_JSON": "${{ toJSON(needs) }}",
        "CI_PYTEST_EXPECTED_GROUPS": "${{ inputs.pytest_expected_groups }}",
        "CI_PYTEST_INDEX": "${{ inputs.pytest_index }}",
        "CI_PYTEST_PARTITION": "${{ inputs.pytest_partition }}",
    }
    for domain, owned in (
        ("backend", BACKEND_STEPS),
        ("frontend", (*FRONTEND_STEPS, *EXTENSION_STEPS)),
    ):
        job = jobs[domain]
        assert job["runs-on"] == "ubuntu-24.04" and job["timeout-minutes"] == 45
        assert "if" not in job and job["needs"] == "preflight"
        assert job["env"] == {
            "CI_PREDECESSOR_VERIFIED": "${{ needs.preflight.outputs.verified }}"
        }
        assert "continue-on-error" not in job
        assert job["outputs"]["proof"] == "${{ steps.gate.outputs.proof }}"
        steps = job["steps"]
        assert [s["id"] for s in steps] == ["checkout", "scope", *owned, "gate"]
        assert steps[0]["with"] == {"fetch-depth": 0, "persist-credentials": False}
        assert steps[1]["run"].endswith("ci_contract scope")
        assert steps[-1]["if"] == "${{ always() }}"
        assert steps[-1]["run"].endswith("ci_contract gate")
        assert steps[-1]["env"]["CI_DOMAIN"] == domain
        assert steps[-1]["env"]["CI_JOB_STATUS"] == "${{ job.status }}"
        assert steps[-1]["env"]["CI_STEPS_JSON"] == "${{ toJSON(steps) }}"
        for step in steps:
            if step["id"] in FRONTEND_STEPS:
                assert step["if"] == (
                    "${{ steps.scope.outputs.mode == 'business' "
                    "&& steps.scope.outputs.frontend != 'none' }}"
                )
            elif step["id"] in BACKEND_STEPS:
                assert step["if"] == "${{ steps.scope.outputs.mode == 'business' }}"
            elif step["id"] in EXTENSION_STEPS:
                assert step["if"] == (
                    "${{ steps.scope.outputs.mode == 'business' "
                    "&& steps.scope.outputs.extension == 'true' }}"
                )
    for job in jobs.values():
        assert "continue-on-error" not in job
        for step in job["steps"]:
            assert "continue-on-error" not in step
            assert "|| true" not in step.get("run", "")
            if "uses" in step:
                assert re.fullmatch(
                    r"actions/(checkout|setup-python|setup-node)@[0-9a-f]{40}",
                    step["uses"],
                )
    backend = {s["id"]: s for s in jobs["backend"]["steps"]}
    assert "backend_tests" not in backend
    assert "ci_pytest_partition" in backend["independent_collection"]["run"]
    assert jobs["backend"]["outputs"]["collection"] == (
        "${{ steps.independent_collection.outputs.collection }}"
    )
    # The matrix job must install with exactly the same command as collection.
    peer = jobs["backend_peer"]
    assert peer["if"] == "${{ needs.preflight.outputs.mode == 'business' }}"
    assert peer["needs"] == "preflight" and peer["runs-on"] == "ubuntu-24.04"
    assert peer["timeout-minutes"] == (
        "${{ github.event_name == 'workflow_dispatch' && "
        "inputs.pytest_expected_groups == 'serial' && 75 || 45 }}"
    )
    assert peer["steps"][0]["with"] == {"fetch-depth": 1, "persist-credentials": False}
    assert [s["id"] for s in peer["steps"]] == [
        "checkout",
        "python",
        "node",
        "backend_install",
        "versions",
        "backend_tests",
        "gate",
    ]
    gate = peer["steps"][-1]
    assert gate["if"] == "${{ always() }}"
    assert gate["run"].endswith("ci_contract pytest-gate")
    assert gate["env"] == {
        "CI_STEPS_JSON": "${{ toJSON(steps) }}",
        "CI_JOB_STATUS": "${{ job.status }}",
    }
    for step in peer["steps"][:-1]:
        assert "if" not in step
        if step["id"] not in {"checkout", "backend_tests"}:
            serial = backend[step["id"]]
            assert step.get("run") == serial.get("run")
            assert step.get("uses") == serial.get("uses")
            assert step.get("with") == serial.get("with")
    command = peer["steps"][-2]
    assert command["run"].startswith('test "$(git rev-parse HEAD)" = "$GITHUB_SHA"\n')
    assert "ci_pytest_profile --basetemp" in command["run"]
    assert "--durations" not in command["run"]
    assert command["env"] == {
        "GMI_CI_SUITE_SHA": "${{ github.sha }}",
        "GMI_CI_CURRENT": (
            "${{ github.event_name == 'push' || (inputs.pytest_expected_groups == "
            "'2' && inputs.pytest_partition == '' && inputs.pytest_index == '') }}"
        ),
        "GMI_CI_PARTITION": "${{ inputs.pytest_partition }}",
        "GMI_CI_GROUP": "${{ matrix.group }}",
    }
    assert peer["strategy"] == {
        "fail-fast": False,
        "matrix": {"group": "${{ fromJSON(needs.preflight.outputs.groups) }}"},
    }
    assert peer["outputs"] == {
        f"receipt{i}": "${{ steps.backend_tests.outputs.receipt" + str(i) + " }}"
        for i in range(8)
    }
    for control in (
        "ci_pytest_plan.py",
        "ci_pytest_timings.json",
        "ci_pytest_cases.py",
    ):
        assert classify(["backend/tools/verification/" + control]) == classify(None)
    frontend = {s["id"]: s for s in jobs["frontend"]["steps"]}
    lock = "--constraint ../.github/ci-pytest-constraints.txt"
    peer_install = next(s for s in peer["steps"] if s["id"] == "backend_install")
    for setup in (backend["backend_install"], peer_install, frontend["bundle_install"]):
        assert setup["working-directory"] == "backend"
        install = setup["run"]
        assert f"-m pip install {lock} -e " in install.splitlines()[0]
        assert "GITHUB_EVENT_NAME" not in install and "github.event_name" not in install
    assert "steps.web_python.outputs.python-path" in frontend["bundle"]["run"]
    assert "load_protected_bundle" in frontend["bundle"]["run"]
    service = render["services"][0]
    assert service["buildCommand"].startswith("python -m pip install ./backend && ")
    assert len(render["services"]) == 1
    assert service["autoDeployTrigger"] in {"off", "checksPass"}
    assert service["buildFilter"] == {"ignoredPaths": list(DOCUMENT_PATHS)}
    assert service["plan"] == "1c-2g" and service["branch"] == "main"
    assert service["numInstances"] == 1
    assert service["healthCheckPath"] == "/health/ready"
    assert service["maxShutdownDelaySeconds"] == 300
    env = {v["key"]: v for v in service["envVars"]}
    for key in ("GMI_BFF_MODE", "GMI_RENDER_INGRESS"):
        assert env[key] == {"key": key, "sync": False}


def _fixture_git(tmp_path: Path) -> Callable[..., str]:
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

    return git


def test_shared_rename_and_deletion_survive_later_document_commit(
    tmp_path: Path,
) -> None:
    git = _fixture_git(tmp_path)
    shared = "backend/src/game_market_intel/api/shared.py"
    removed = "frontend/src/shared contract.ts"
    reviewed = "backend/tools/verification/research_cost_luna.py"
    document = "docs/含 空格.md"
    git("init", "--quiet")
    for path in (shared, removed):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("synthetic fixture", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "base")
    before = git("rev-parse", "HEAD")

    (tmp_path / reviewed).parent.mkdir(parents=True)
    (tmp_path / shared).rename(tmp_path / reviewed)
    (tmp_path / removed).unlink()
    (tmp_path / "backend/README.md").write_text("metadata", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "shared rename and deletion")
    moved = git("rev-parse", "HEAD")
    assert set(changed_paths(tmp_path, before, moved)) == {
        shared,
        removed,
        reviewed,
        "backend/README.md",
    }

    (tmp_path / document).parent.mkdir()
    (tmp_path / document).write_text("documentation", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "later documentation")
    head = git("rev-parse", "HEAD")
    assert changed_paths(tmp_path, moved, head) == [document]
    paths = changed_paths(tmp_path, before, head)
    assert set(paths) == {shared, removed, reviewed, "backend/README.md", document}
    assert classify(paths) == {
        "mode": "business",
        "frontend": "all",
        "extension": "true",
    }


def test_screen_staged_and_intermediate_text_without_echo(tmp_path: Path) -> None:
    git = _fixture_git(tmp_path)
    git("init", "--quiet")
    note = tmp_path / "README.md"
    note.write_text("public\n", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "base")
    base = git("rev-parse", "HEAD")
    marker = "resp_" + "a" * 50
    note.write_text("public\n" + marker, encoding="utf-8")
    git("add", ".")
    note.write_text("public\n", encoding="utf-8")
    assert screen(tmp_path) == {"model reference"}
    git("commit", "--quiet", "-m", "temporary")
    middle = git("rev-parse", "HEAD")
    git("add", ".")
    assert not screen(tmp_path)
    git("commit", "--quiet", "-m", "removed")
    end = git("rev-parse", "HEAD")
    assert not changed_paths(tmp_path, base, end)
    check_public_push(tmp_path, middle, end)
    with pytest.raises(ValueError) as failure:
        check_public_push(tmp_path, base, end)
    assert str(failure.value) == "Review public text for model reference"
    git("commit", "--quiet", "--allow-empty", "-m", marker)
    assert screen(tmp_path, (end, git("rev-parse", "HEAD"))) == {"model reference"}
    with pytest.raises(ValueError, match="Cannot verify"):
        check_public_push(tmp_path, end, base)


@pytest.mark.parametrize("verified", [True, False])
def test_public_preflight_precedes_scope_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verified: bool
) -> None:
    git = _fixture_git(tmp_path)
    git("init", "--quiet")
    git("commit", "--quiet", "--allow-empty", "-m", "start")
    base = git("rev-parse", "HEAD")
    note = tmp_path / "README.md"
    note.write_text("public", encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "-m", "documentation")
    head = git("rev-parse", "HEAD")
    event, output = tmp_path / "event", tmp_path / "output"
    root = tmp_path / "backend/tools/verification/ci_contract.py"
    monkeypatch.setattr("tools.verification.ci_contract.__file__", str(root))
    monkeypatch.setattr(sys, "argv", ["ci_contract", "scope"])
    for key, value in {
        "GITHUB_SHA": head,
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_JOB": "preflight",
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_OUTPUT": str(output),
        "GITHUB_RUN_ATTEMPT": "1",
        "CI_PREDECESSOR_VERIFIED": str(verified).lower(),
    }.items():
        monkeypatch.setenv(key, value)
    valid = {"before": base, "after": head, "forced": False}
    for raw in (
        None,
        "{",
        "{}",
        json.dumps({**valid, "after": base}),
        json.dumps({**valid, "before": head}),
        json.dumps({**valid, "forced": True}),
    ):
        if raw is not None:
            event.write_text(raw, encoding="utf-8")
        with pytest.raises(ValueError, match="publication"):
            main()
        assert not output.exists()
    event.write_text(json.dumps(valid), encoding="utf-8")
    main()
    expected = "docs" if verified else "business"
    assert f"mode={expected}" in output.read_text().splitlines()
    output.unlink()
    git("commit", "--quiet", "--allow-empty", "-m", "req_" + "f" * 32)
    updated = git("rev-parse", "HEAD")
    monkeypatch.setenv("GITHUB_SHA", updated)
    event.write_text(json.dumps({**valid, "after": updated}), encoding="utf-8")
    with pytest.raises(ValueError, match="model reference"):
        main()
    assert not output.exists()


def test_screen_reports_only_known_categories() -> None:
    for kind, value in (
        ("credential", b"sk-" + b"x" * 40),
        ("private key", b"-----BEGIN " + b"PRIVATE KEY-----"),
        ("connection", b"postgresql://demo:" + b"x" * 20 + b"@localhost/fixture"),
        ("authorization", b"Bearer " + b"x" * 30),
        ("model reference", b"req_" + b"a" * 32),
        ("model reference", b"resp_" + b"a-_" * 17),
        ("deployment reference", b"dep-" + b"a" * 10),
        ("connection", b"postgresql://demo:" + b"x@localhost/fixture"),
    ):
        assert findings(b"+" + value) == {kind}
        assert not findings(b"-" + value)
    assert not findings(b"+task-" + b"long" * 15)
    path = "backend/tools/verification/publication_screen.py"
    assert classify([path]) == classify(None)


def test_complete_push_detects_prior_commit_deletion_and_rename(tmp_path: Path) -> None:
    git = _fixture_git(tmp_path)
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
