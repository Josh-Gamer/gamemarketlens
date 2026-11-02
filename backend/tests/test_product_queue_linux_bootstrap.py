"""Refuse wrong ownership/exposure before isolated bootstrap can write SQL."""

from copy import deepcopy
from typing import Any
from uuid import UUID

import pytest

from tools.verification.product_queue_linux_boundary import (
    PG_IMAGE,
    namespace_suffix,
    target,
)

TASK = UUID("e39175a9-c681-49ce-bb87-ae6bcd2c3f87")
SUFFIX = TASK.hex[:12]


def fixture() -> tuple[dict[str, Any], dict[str, Any]]:
    labels = {"gmi.task": str(TASK), "gmi.slice": "phase-6g-r6"}
    network = {
        "Name": "gmi-queue-net-" + SUFFIX,
        "Labels": labels,
        "Internal": True,
        "Containers": {"synthetic-id": {}},
    }
    info = {
        "Id": "synthetic-id",
        "Name": "/gmi-r6-" + SUFFIX,
        "Image": PG_IMAGE,
        "Config": {"Labels": labels},
        "State": {"Running": True},
        "NetworkSettings": {
            "Networks": {network["Name"]: {}},
            "Ports": {"5432/tcp": []},
        },
        "HostConfig": {
            "NetworkMode": network["Name"],
            "PortBindings": {},
            "Privileged": False,
            "Binds": None,
        },
    }
    return deepcopy(info), deepcopy(network)


def test_private_synthetic_target() -> None:
    info, network = fixture()
    assert target(info, network) == TASK


@pytest.mark.parametrize(
    "change",
    [
        "foreign_owner",
        "external_network",
        "extra_endpoint",
        "extra_network",
        "published_port",
        "requested_port",
        "wrong_image",
        "privileged",
        "host_mount",
        "stopped",
    ],
)
def test_untrusted_bootstrap_target_refused(change: str) -> None:
    info, network = fixture()
    if change == "foreign_owner":
        info["Config"]["Labels"]["gmi.task"] = str(UUID(int=4))
    elif change == "external_network":
        network["Internal"] = False
    elif change == "extra_endpoint":
        network["Containers"]["other"] = {}
    elif change == "extra_network":
        info["NetworkSettings"]["Networks"]["bridge"] = {}
    elif change == "published_port":
        info["NetworkSettings"]["Ports"]["5432/tcp"] = [{"HostIp": "127.0.0.1"}]
    elif change == "requested_port":
        info["HostConfig"]["PortBindings"] = {"5432/tcp": [{"HostPort": "5432"}]}
    elif change == "wrong_image":
        info["Image"] = "unverified"
    elif change == "privileged":
        info["HostConfig"]["Privileged"] = True
    elif change == "host_mount":
        info["HostConfig"]["Binds"] = ["/var/run/docker.sock:/var/run/docker.sock"]
    else:
        info["State"]["Running"] = False
    with pytest.raises(AssertionError):
        target(info, network)


def test_namespace_path_never_bootstraps_on_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "tools.verification.product_queue_linux_boundary.sys.platform", "win32"
    )
    with pytest.raises(AssertionError):
        namespace_suffix("gmi-r6-" + SUFFIX, TASK)
