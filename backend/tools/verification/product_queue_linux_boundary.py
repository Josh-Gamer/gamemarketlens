"""Pure ownership and isolation checks for synthetic Linux SQL bootstrap."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

PG_IMAGE = "sha256:4ef4dbc939d61acea57712655ddb4b4ab27419c913f94cca0cd57cb3ea3c2280"


def namespace_suffix(container: str, task: UUID) -> str:
    """Refuse host, root, network egress and Docker-socket access before SQL."""
    assert isinstance(task, UUID) and sys.platform == "linux"
    uid = getattr(os, "getuid", None)
    assert callable(uid) and uid() == 10001 and Path("/.dockerenv").is_file()
    assert not Path("/var/run/docker.sock").exists()
    routes = Path("/proc/net/route").read_text(encoding="utf-8").splitlines()
    assert all(line.split()[1] != "00000000" for line in routes[1:])
    suffix = task.hex[:12]
    assert container == "gmi-r6-" + suffix
    return suffix


def target(info: dict[str, Any], network: dict[str, Any]) -> UUID:
    task = UUID(info["Config"]["Labels"]["gmi.task"])
    suffix = task.hex[:12]
    labels = {"gmi.task": str(task), "gmi.slice": "phase-6g-r6"}
    assert info["Name"] == "/gmi-r6-" + suffix
    assert info["Config"]["Labels"] == labels and info["State"]["Running"] is True
    assert info["Image"] == PG_IMAGE
    assert list(info["NetworkSettings"]["Networks"]) == ["gmi-queue-net-" + suffix]
    assert network["Name"] == "gmi-queue-net-" + suffix
    assert network["Labels"] == labels and network["Internal"] is True
    assert set(network["Containers"]) == {info["Id"]}
    assert not info["HostConfig"]["PortBindings"]
    assert not any(info["NetworkSettings"]["Ports"].values())
    assert not info["HostConfig"]["Privileged"]
    assert not info["HostConfig"].get("Binds")
    assert info["HostConfig"]["NetworkMode"] == network["Name"]
    return task
