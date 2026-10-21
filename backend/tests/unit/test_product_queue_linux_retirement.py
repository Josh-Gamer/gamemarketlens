"""Network retirement protects active/unowned resources and retained evidence."""

import json
from pathlib import Path
from typing import Any

import pytest

from tools.verification import product_queue_linux_host as host


@pytest.fixture
def completed_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    task = "12345678-1234-4234-8234-123456789abc"
    suffix = "123456781234"
    container = "gmi-r6-" + suffix
    labels = {"gmi.task": task, "gmi.slice": "phase-6g-r6"}
    info = {
        "Id": "container-id",
        "Config": {"Labels": labels},
        "State": {"Status": "exited", "Running": False},
    }
    network = {
        "Id": "network-id",
        "Name": "gmi-queue-net-" + suffix,
        "Labels": labels.copy(),
        "Internal": True,
        "Containers": {},
    }
    marker = tmp_path / ("queue-test-" + suffix + "-manifest.json")
    marker.write_text(
        json.dumps({"exit": 1, "stopped": True, "ended": "2026-10-19T11:00:00Z"}),
        encoding="utf-8",
    )
    log = tmp_path / "retained.log"
    log.write_text("original failure evidence\n", encoding="utf-8")
    calls: list[tuple[str, ...]] = []

    def docker(*args: str) -> str:
        calls.append(args)
        if args[0] == "inspect":
            return json.dumps([info])
        if args[0] == "ps":
            return container
        if args[:2] == ("network", "inspect"):
            return json.dumps([network])
        if args[:2] == ("network", "rm"):
            return "network-id"
        if args[:2] == ("network", "ls"):
            return "other-id unrelated-network"
        raise AssertionError(args)

    monkeypatch.setattr(host, "docker", docker)
    return container, marker, info, network, calls, log


def test_only_ended_empty_owned_network_is_removed(completed_network: Any) -> None:
    container, marker, _, network, calls, log = completed_network
    original = marker.read_bytes()
    receipt = host.retire_network(container, marker)
    assert receipt["removed"] is True
    assert ("network", "rm", network["Id"]) in calls
    assert not any(call[0] in ("stop", "rm", "prune") for call in calls)
    assert marker.read_bytes() == original
    assert log.read_text(encoding="utf-8") == "original failure evidence\n"
    assert receipt["containers_and_logs_retained"] is True


@pytest.mark.parametrize(
    "reason", ["active", "owner", "label", "endpoint", "external", "unfinished", "name"]
)
def test_unsafe_retirement_never_removes_network(
    completed_network: Any, reason: str
) -> None:
    container, marker, info, network, calls, _ = completed_network
    if reason == "active":
        info["State"] = {"Status": "running", "Running": True}
    elif reason == "owner":
        info["Config"]["Labels"] = dict(
            info["Config"]["Labels"], **{"gmi.slice": "other"}
        )
    elif reason == "label":
        network["Labels"]["gmi.slice"] = "other"
    elif reason == "endpoint":
        network["Containers"] = {"active-id": {"Name": "active"}}
    elif reason == "external":
        network["Internal"] = False
    elif reason == "unfinished":
        marker.write_text('{"stopped": false, "exit": null}', encoding="utf-8")
    elif reason == "name":
        container = "unrelated"
    with pytest.raises(ValueError):
        host.retire_network(container, marker)
    assert not any(call[:2] == ("network", "rm") for call in calls)


def test_prior_receipt_is_preserved(completed_network: Any) -> None:
    container, marker, _, _, calls, _ = completed_network
    receipt = marker.with_name(
        marker.name.replace("-manifest.json", "-network-retirement.json")
    )
    receipt.write_text("prior receipt", encoding="utf-8")
    with pytest.raises(FileExistsError):
        host.retire_network(container, marker)
    assert receipt.read_text(encoding="utf-8") == "prior receipt"
    assert not any(call[:2] == ("network", "rm") for call in calls)
