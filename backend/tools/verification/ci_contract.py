"""Small, credential-free push scope and required-step checks for G18L CI."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

DOCUMENT_PATHS = (
    "AGENTS.md",
    "PROJECT_HANDOFF.md",
    "PROJECT_PHASE_CONTEXT.md",
    "README.md",
    "docs/**",
)
BACKEND_STEPS = (
    "python",
    "node",
    "backend_install",
    "versions",
    "ruff_format",
    "ruff_check",
    "mypy",
    "backend_tests",
    "offline_cli",
)
FRONTEND_STEPS = (
    "web_python",
    "bundle_install",
    "build_node",
    "frontend_install",
    "frontend_typecheck",
    "frontend_tests",
    "protected_build",
    "bundle",
)
BUSINESS_STEPS = (*BACKEND_STEPS, *FRONTEND_STEPS)
EXTENSION_STEPS = (
    "extension_install",
    "extension_typecheck",
    "extension_tests",
    "extension_build",
)
# Backend-owned changes retain full backend CI without frontend installation.
# These finite owners directly validate/deliver browser assets or the CI rules;
# they keep the frontend gate even when the complete push has no frontend path.
CI_CONTROL_PATHS = {
    "backend/tools/verification/ci_contract.py",
    "backend/tools/verification/ci_predecessor.py",
    "backend/tools/verification/publication_screen.py",
    "backend/tools/verification/ci_pytest_partition.py",
    "backend/tools/verification/ci_pytest_profile.py",
    "backend/tests/unit/test_ci_pytest_partition.py",
    "backend/tests/unit/test_ci_predecessor.py",
}
BACKEND_FRONTEND_PATHS = {
    *CI_CONTROL_PATHS,
    "backend/src/game_market_intel/api/web_bundle.py",
    "backend/tests/unit/test_web_bundle.py",
    "backend/src/game_market_intel/sources/steam_store_browser_capsule.py",
    "backend/tests/unit/test_ci_contract.py",
}
# Only these reviewed leaf families receive narrower frontend scheduling.
# Shared session/transport, configuration, mixed and unknown changes use all.
REPORT_LEAVES = {
    "frontend/src/reportWorkflow.tsx",
    "frontend/src/reportWorkflow.test.tsx",
}


def is_document(path: str) -> bool:
    return path in DOCUMENT_PATHS[:-1] or path.startswith("docs/")


def is_backend_only(path: str) -> bool:
    """Classify canonical backend paths, retaining explicit browser/CI owners."""
    if "\\" in path or any(part in {"", ".", ".."} for part in path.split("/")):
        return False
    return path.startswith("backend/") and path not in BACKEND_FRONTEND_PATHS


def classify(paths: Sequence[str] | None) -> dict[str, str]:
    """Unknown/empty scopes fail safe to the complete baseline, never docs."""
    business = [path for path in paths or () if not is_document(path)]
    if paths and not business:
        return {"mode": "docs", "frontend": "none", "extension": "false"}
    frontend = "all"
    if business and all(is_backend_only(path) for path in business):
        frontend = "none"
    elif business and all(path in REPORT_LEAVES for path in business):
        frontend = "reports"
    extension = not business or any(
        not path.startswith("backend/") or path in CI_CONTROL_PATHS for path in business
    )
    return {
        "mode": "business",
        "frontend": frontend,
        "extension": str(extension).lower(),
    }


def changed_paths(root: Path, before: str, head: str) -> list[str]:
    """Compare the entire push, without API pagination or rename information loss."""
    if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (before, head)):
        raise ValueError("Invalid push commit identity.")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", before, head],
        cwd=root,
        check=True,
        capture_output=True,
        timeout=30,
    )
    result = subprocess.run(
        ["git", "diff", "--no-renames", "--name-only", "-z", before, head, "--"],
        cwd=root,
        check=True,
        capture_output=True,
        timeout=30,
    )
    return [
        name.decode("utf-8", "strict") for name in result.stdout.split(b"\0") if name
    ]


def check_steps(
    steps: Mapping[str, object], job_status: str, domain: str = "all"
) -> list[str]:
    """Reject failure, cancellation, neutral, skipped or missing required work."""
    if job_status != "success":
        raise ValueError("The job was not successful before the final gate.")
    scope = steps.get("scope")
    if not isinstance(scope, dict):
        raise ValueError("Missing scope result.")
    outputs = scope.get("outputs")
    if not isinstance(outputs, dict):
        raise ValueError("Missing scope outputs.")
    mode, frontend, extension = (
        outputs.get(key) for key in ("mode", "frontend", "extension")
    )
    if mode == "docs":
        if frontend != "none" or extension != "false":
            raise ValueError("Invalid documentation exclusion.")
        required = ["checkout", "scope"]
        excluded = [*BUSINESS_STEPS, *EXTENSION_STEPS]
    elif (
        mode == "business"
        and frontend in {"none", "all", "reports"}
        and extension in {"true", "false"}
        and (frontend != "none" or extension == "false")
    ):
        required = ["checkout", "scope", *BACKEND_STEPS]
        excluded = []
        if frontend == "none":
            excluded.extend(FRONTEND_STEPS)
        else:
            required.extend(FRONTEND_STEPS)
        if extension == "true":
            required.extend(EXTENSION_STEPS)
        else:
            excluded.extend(EXTENSION_STEPS)
    else:
        raise ValueError("Invalid business scope.")
    if domain == "backend":
        owned = {"checkout", "scope", *BACKEND_STEPS}
    elif domain == "frontend":
        owned = {"checkout", "scope", *FRONTEND_STEPS, *EXTENSION_STEPS}
    elif domain == "all":
        owned = {"checkout", "scope", *BUSINESS_STEPS, *EXTENSION_STEPS}
    else:
        raise ValueError("Unknown CI job domain.")
    required = [name for name in required if name in owned]
    excluded = [name for name in excluded if name in owned]
    for name in (*required, *excluded):
        result = steps.get(name)
        expected = "success" if name in required else "skipped"
        if not isinstance(result, dict) or any(
            result.get(field) != expected for field in ("outcome", "conclusion")
        ):
            raise ValueError(f"Unexpected or missing result for {name}.")
    return required


def job_scope(base: Mapping[str, str], domain: str, attempt: int) -> dict[str, str]:
    """An explicitly rerun business frontend job covers previously excluded suites."""
    if domain not in {"backend", "frontend", "preflight"} or attempt < 1:
        raise ValueError("Invalid GitHub job or run attempt.")
    selected = dict(base)
    if domain == "frontend" and attempt > 1 and base["mode"] == "business":
        selected.update(frontend="all", extension="true")
    return selected


def verify_jobs(jobs: Mapping[str, object], sha: str) -> None:
    """Each leg must report the same original push scope and exact event SHA."""
    if re.fullmatch(r"[0-9a-f]{40}", sha) is None:
        raise ValueError("Invalid event SHA.")
    preflight = jobs.get("preflight")
    if not isinstance(preflight, dict) or preflight.get("result") != "success":
        raise ValueError("Preflight did not complete.")
    history = preflight.get("outputs")
    if (
        not isinstance(history, dict)
        or history.get("head") != sha
        or history.get("verified") not in ("true", "false")
    ):
        raise ValueError("Missing predecessor decision for this event.")
    proofs = []
    for name in ("backend", "frontend"):
        job = jobs.get(name)
        if not isinstance(job, dict) or job.get("result") != "success":
            raise ValueError(f"Missing or unsuccessful {name} checks.")
        outputs = job.get("outputs")
        proof = outputs.get("proof") if isinstance(outputs, dict) else None
        if not isinstance(proof, str) or not proof.startswith(sha + ":"):
            raise ValueError(f"Missing or stale {name} check receipt.")
        proofs.append(proof)
    proof = proofs[0]
    if proof != proofs[1] or history.get("mode") != proof.split(":")[1]:
        raise ValueError("CI jobs classified different scopes.")
    if history["verified"] == "false" and proof != f"{sha}:business:all:true":
        raise ValueError("An unverified predecessor requires full regression.")


def verify_pytest_groups(
    jobs: Mapping[str, object], sha: str, plan: str, *, current: bool = False
) -> None:
    peer = jobs.get("backend_peer")
    if not isinstance(peer, dict):
        raise ValueError("Missing parallel job status.")
    if current:
        backend = jobs.get("backend")
        if plan or not isinstance(backend, dict):
            raise ValueError("Unexpected current partition inputs.")
        main_outputs, peer_outputs = backend.get("outputs"), peer.get("outputs")
        if not isinstance(main_outputs, dict) or not isinstance(peer_outputs, dict):
            raise ValueError("Both current inventories are required.")
        plan = main_outputs.get("inventory", "")
        if (
            not plan
            or not isinstance(plan, str)
            or plan != peer_outputs.get("inventory1")
        ):
            raise ValueError("The groups collected different current inventories.")
    if not plan:
        if peer.get("result") != "skipped":
            raise ValueError("Unexpected parallel trial on the normal workflow.")
        return
    if len(plan) > 4096:
        raise ValueError("Oversized parallel trial plan.")
    reference = json.loads(plan)
    if not isinstance(reference, dict) or reference.get("sha") != sha:
        raise ValueError("Invalid serial reference for this commit.")
    groups = reference.get("groups")
    if (
        not isinstance(groups, list)
        or len(groups) not in (2, 3)
        or reference.get("parts", 2) != len(groups)
        or not all(isinstance(item, str) for item in groups)
        or len(set(groups)) != len(groups)
    ):
        raise ValueError("Distinct serial group manifests are required.")
    if current:
        suite = reference.get("suite", "")
        skipped = reference.get("collection_skips", "")
        if (
            len(groups) != 2
            or not re.fullmatch(r"[1-9][0-9]*:[0-9a-f]{64}", suite)
            or not re.fullmatch(r"[0-9]+:[0-9a-f]{64}", skipped)
            or sum(int(item.split(":")[0]) for item in groups)
            != int(suite.split(":")[0])
        ):
            raise ValueError("Two groups must cover the complete current collection.")
    for index, expected in enumerate(groups):
        job = jobs.get("backend") if index == 0 else peer
        if not isinstance(job, dict) or job.get("result") != "success":
            raise ValueError("All groups must complete the parallel trial.")
        outputs = job.get("outputs")
        name = f"coverage{index}" if index else "coverage"
        if (
            not re.fullmatch(r"[1-9][0-9]*:[0-9a-f]{64}", expected)
            or not isinstance(outputs, dict)
            or outputs.get(name) != expected
        ):
            raise ValueError("Missing or mismatched executed-test manifest.")
    if len(groups) == 2 and peer["outputs"].get("coverage2"):
        raise ValueError("Unexpected third group receipt.")


def check_public_push(root: Path, before: str, head: str) -> None:
    """Run once, including on docs pushes and after a failed predecessor."""
    from tools.verification.publication_screen import require_clear, screen

    if not isinstance(before, str) or not re.fullmatch(r"[0-9a-f]{40}", before):
        raise ValueError("Invalid publication predecessor.")
    try:
        categories = screen(root, (before, head))
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Cannot verify the public text range.") from None
    require_clear(categories)
    print("Public push text screened.")


def main() -> None:
    """Run one of the isolated workflow checks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("scope", "gate", "verify-jobs"))
    command = parser.parse_args().command
    if command == "verify-jobs":
        needs = json.loads(os.environ["CI_NEEDS_JSON"])
        sha = os.environ["GITHUB_SHA"]
        verify_jobs(needs, sha)
        current = (
            os.environ["GITHUB_EVENT_NAME"] == "push"
            and needs["preflight"]["outputs"]["mode"] == "business"
        )
        verify_pytest_groups(
            needs, sha, os.environ.get("CI_PYTEST_PARTITION", ""), current=current
        )
        print("Backend and frontend verified the same event and scope.")
        return
    if command == "gate":
        steps = json.loads(os.environ["CI_STEPS_JSON"])
        required = check_steps(
            steps, os.environ["CI_JOB_STATUS"], os.environ["CI_DOMAIN"]
        )
        scope = steps["scope"]["outputs"]
        proof = ":".join(
            (
                os.environ["GITHUB_SHA"],
                scope["mode"],
                scope["base_frontend"],
                scope["base_extension"],
            )
        )
        with Path(os.environ["GITHUB_OUTPUT"]).open(
            "a", encoding="utf-8", newline="\n"
        ) as stream:
            stream.write(f"proof={proof}\n")
        print("Verified on this commit: " + ", ".join(required))
        if steps["scope"]["outputs"]["mode"] == "docs":
            print("Documentation exclusion only; no new business acceptance.")
        return
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise ValueError("Only the approved main branch is eligible.")
    root = Path(__file__).resolve().parents[3]
    head = os.environ["GITHUB_SHA"]
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True, encoding="utf-8", timeout=30
    ).strip()
    if actual != head:
        raise ValueError("Checkout and event SHA disagree.")
    event_name = os.environ["GITHUB_EVENT_NAME"]
    paths = None
    if event_name == "push":
        verified = os.environ.get("CI_PREDECESSOR_VERIFIED") == "true"
        preflight = os.environ["GITHUB_JOB"] == "preflight"
        if verified or preflight:
            try:
                event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
                before = event["before"]
            except (KeyError, TypeError, ValueError, OSError):
                if preflight:
                    raise ValueError("Missing publication range.") from None
                print("Push range unavailable. Running full regression.")
            else:
                if preflight:
                    if event.get("after") != head or event.get("forced") is not False:
                        raise ValueError("Unverified publication event.")
                    check_public_push(root, before, head)
                if verified:
                    try:
                        paths = changed_paths(root, before, head)
                    except (TypeError, ValueError, OSError, subprocess.SubprocessError):
                        print("Push range unavailable. Running full regression.")
    elif event_name != "workflow_dispatch":
        raise ValueError("Unsupported CI event.")
    base = classify(paths)
    scope = job_scope(
        base, os.environ["GITHUB_JOB"], int(os.environ["GITHUB_RUN_ATTEMPT"])
    )
    scope.update(base_frontend=base["frontend"], base_extension=base["extension"])
    with Path(os.environ["GITHUB_OUTPUT"]).open(
        "a", encoding="utf-8", newline="\n"
    ) as stream:
        stream.write("".join(f"{key}={value}\n" for key, value in scope.items()))
    print(
        json.dumps(
            {"event": event_name, "ref": "refs/heads/main", "sha": head, **scope}
        )
    )


if __name__ == "__main__":
    main()
