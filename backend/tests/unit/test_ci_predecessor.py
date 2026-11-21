"""Only the matching successful parent run can authorize scoped CI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from tools.verification import ci_contract, ci_predecessor

HEAD = "a" * 40
BEFORE = "b" * 40


def response() -> dict[str, Any]:
    repository = {"id": 11, "full_name": ci_predecessor.REPOSITORY}
    run = {
        "head_sha": BEFORE,
        "head_branch": "main",
        "path": ".github/workflows/ci.yml",
        "repository": dict(repository),
        "head_repository": dict(repository),
        "event": "push",
        "status": "completed",
        "conclusion": "success",
    }
    return {"total_count": 1, "workflow_runs": [run]}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("head_sha", HEAD),
        ("head_branch", "other"),
        ("path", ".github/workflows/other.yml"),
        ("event", "pull_request"),
        ("status", "in_progress"),
        ("conclusion", "failure"),
        ("conclusion", "cancelled"),
        ("conclusion", "skipped"),
        ("head_repository", {"id": 12, "full_name": ci_predecessor.REPOSITORY}),
        ("repository", {"id": 11, "full_name": "another/repo"}),
    ],
)
def test_mismatched_or_unfinished_run_requires_full(field: str, value: object) -> None:
    envelope = response()
    assert ci_predecessor.successful_run(envelope, BEFORE, "11")
    envelope["workflow_runs"][0][field] = value
    assert not ci_predecessor.successful_run(envelope, BEFORE, "11")


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (200, json.dumps(response()).encode(), True),
        (200, b'{"total_count":1,"workflow_runs":[]}', False),
        (200, b'{"total_count":2,"workflow_runs":[]}', False),
        (200, b"invalid", False),
        (200, b" " * (ci_predecessor.MAX_RESPONSE_BYTES + 1), False),
        (302, b"", False),
        (403, b"", False),
        (503, b"", False),
    ],
    ids=[
        "green",
        "missing",
        "ambiguous",
        "invalid",
        "oversize",
        "redirect",
        "403",
        "503",
    ],
)
def test_one_metadata_request_without_redirect_or_retry(
    monkeypatch: pytest.MonkeyPatch, status: int, body: bytes, expected: bool
) -> None:
    transport = Mock()
    monkeypatch.setattr(ci_predecessor, "HTTPSConnection", transport)
    wire = transport.return_value
    wire.getresponse.return_value.status = status
    wire.getresponse.return_value.read.return_value = body
    event = {"before": BEFORE, "after": HEAD, "forced": False}
    assert ci_predecessor.previous_passed(event, HEAD, "11", "fixture") is expected
    transport.assert_called_once_with("api.github.com", timeout=8)
    wire.request.assert_called_once()
    assert wire.request.call_args.args == (
        "GET",
        f"/repos/{ci_predecessor.REPOSITORY}/actions/workflows/ci.yml/runs"
        f"?branch=main&head_sha={BEFORE}&per_page=1",
    )
    wire.close.assert_called_once()
    wire.reset_mock()
    wire.getresponse.side_effect = TimeoutError()
    assert not ci_predecessor.previous_passed(event, HEAD, "11", "fixture")
    wire.request.assert_called_once()


def test_forced_push_and_missing_identity_do_not_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = Mock()
    monkeypatch.setattr(ci_predecessor, "HTTPSConnection", transport)
    event = {"before": BEFORE, "after": HEAD, "forced": False}
    for patch in ({"forced": True}, {"before": "0" * 40}, {"after": BEFORE}):
        assert not ci_predecessor.previous_passed(
            {**event, **patch}, HEAD, "11", "fixture"
        )
    assert not ci_predecessor.previous_passed(event, HEAD, "11", "")
    transport.assert_not_called()


@pytest.mark.parametrize(
    ("repo", "ref", "event", "expected"),
    [
        (ci_predecessor.REPOSITORY, "refs/heads/main", "push", True),
        ("foreign/project", "refs/heads/main", "push", False),
        (ci_predecessor.REPOSITORY, "refs/heads/test", "push", False),
        (ci_predecessor.REPOSITORY, "refs/heads/main", "workflow_dispatch", False),
    ],
)
def test_preflight_queries_only_original_repository_push(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    repo: str,
    ref: str,
    event: str,
    expected: bool,
) -> None:
    body = tmp_path / "push.json"
    body.write_text("{}", encoding="utf-8")
    output = tmp_path / "decision"
    probe = Mock(return_value=True)
    monkeypatch.setattr(ci_predecessor, "previous_passed", probe)
    for key, value in {
        "GITHUB_REPOSITORY": repo,
        "GITHUB_REPOSITORY_ID": "11",
        "GITHUB_REF": ref,
        "GITHUB_EVENT_NAME": event,
        "GITHUB_EVENT_PATH": str(body),
        "GITHUB_SHA": HEAD,
        "GITHUB_OUTPUT": str(output),
    }.items():
        monkeypatch.setenv(key, value)
    ci_predecessor.main()
    assert probe.call_count == int(expected)
    assert output.read_text().strip() == f"verified={str(expected).lower()}"


@pytest.mark.parametrize("path", ["docs/followup.md", "backend/repair.py"])
@pytest.mark.parametrize("verdict", ["true", "false", "missing"])
def test_unknown_predecessor_forces_full_push_scope(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, path: str, verdict: str
) -> None:
    event = tmp_path / "push.json"
    event.write_text(json.dumps({"before": BEFORE}), encoding="utf-8")
    output = tmp_path / "scope"
    monkeypatch.setattr(sys, "argv", ["ci_contract", "scope"])
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: HEAD)
    diff = Mock(return_value=[path])
    monkeypatch.setattr(ci_contract, "changed_paths", diff)
    for key, value in {
        "GITHUB_SHA": HEAD,
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_JOB": "frontend",
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_OUTPUT": str(output),
        "GITHUB_RUN_ATTEMPT": "1",
        "CI_PREDECESSOR_VERIFIED": verdict,
    }.items():
        monkeypatch.setenv(key, value)
    ci_contract.main()
    fields = dict(line.split("=", 1) for line in output.read_text().splitlines())
    expected = ci_contract.classify([path] if verdict == "true" else None)
    assert all(fields[key] == value for key, value in expected.items())
    assert diff.call_count == int(verdict == "true")
