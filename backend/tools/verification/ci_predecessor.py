"""Check one predecessor run for this private workflow. Unknown means full CI."""

from __future__ import annotations

import json
import os
import re
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

REPOSITORY = "Josh-Gamer/gamemarketlens"
WORKFLOW = ".github/workflows/ci.yml"
MAX_RESPONSE_BYTES = 128 * 1024


def successful_run(payload: object, before: str, repository_id: str) -> bool:
    if not isinstance(payload, dict) or payload.get("total_count") != 1:
        return False
    runs = payload.get("workflow_runs")
    if not isinstance(runs, list) or len(runs) != 1 or not isinstance(runs[0], dict):
        return False
    run = runs[0]
    for key in ("repository", "head_repository"):
        owner = run.get(key)
        if not isinstance(owner, dict) or str(owner.get("id")) != repository_id:
            return False
        if owner.get("full_name") != REPOSITORY:
            return False
    return (
        run.get("head_sha") == before
        and run.get("head_branch") == "main"
        and run.get("path") == WORKFLOW
        and run.get("event") in ("push", "workflow_dispatch")
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
    )


def previous_passed(event: object, head: str, repository_id: str, token: str) -> bool:
    if not isinstance(event, dict) or event.get("after") != head:
        return False
    before = event.get("before")
    if (
        not isinstance(before, str)
        or not re.fullmatch(r"[0-9a-f]{40}", before)
        or before == "0" * 40
        or before == head
        or event.get("forced") is not False
        or not repository_id.isdecimal()
        or not token
    ):
        return False
    path = (
        f"/repos/{REPOSITORY}/actions/workflows/ci.yml/runs"
        f"?branch=main&head_sha={before}&per_page=1"
    )
    connection = HTTPSConnection("api.github.com", timeout=8)
    try:
        connection.request(
            "GET",
            path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "GMI-CI-predecessor",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            return False
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            return False
        return successful_run(json.loads(raw), before, repository_id)
    except (HTTPException, OSError, ValueError):
        return False
    finally:
        connection.close()


def main() -> None:
    verified = False
    if (
        os.environ["GITHUB_EVENT_NAME"] == "push"
        and os.environ["GITHUB_REF"] == "refs/heads/main"
        and os.environ["GITHUB_REPOSITORY"] == REPOSITORY
    ):
        try:
            event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        except (OSError, ValueError):
            event = None
        if event is not None:
            verified = previous_passed(
                event,
                os.environ["GITHUB_SHA"],
                os.environ["GITHUB_REPOSITORY_ID"],
                os.environ.get("GMI_CI_ACTIONS_TOKEN", ""),
            )
    with Path(os.environ["GITHUB_OUTPUT"]).open(
        "a", encoding="utf-8", newline="\n"
    ) as stream:
        stream.write(f"verified={str(verified).lower()}\n")
    print("Predecessor verified." if verified else "Full regression required.")


if __name__ == "__main__":
    main()
