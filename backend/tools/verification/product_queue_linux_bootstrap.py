"""Prepare the unchanged synthetic SQL fixture inside its isolated namespace.

The host verifies task ownership and network/resource isolation before starting
the existing image. Only bootstrap transport changes; migrations, fixture
builders, product clocks, mock guards and independent ownership checks remain.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

from tools.verification.product_queue_linux_boundary import target
from tools.verification.product_queue_linux_host import BACKEND, IMAGE, docker


def child(task: UUID, output: Path) -> None:
    from tools.verification.offline_isolation import (
        assert_canonical_offline_child_environment,
        attest_offline_cli_guards,
        build_offline_child_environment,
        installed_offline_cli_guards,
    )
    from tools.verification.product_queue_pipeline import prepare_server_fixture
    from tools.verification.r6_browser_database import database

    assert sys.platform == "linux" and os.getuid() == 10001
    assert output == Path("/run/gml-bootstrap/fixture") and not output.exists()
    os.environ.clear()
    os.environ.update(build_offline_child_environment(BACKEND, base_environment={}))
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    with (
        installed_offline_cli_guards(),
        database(
            "gmi-r6-" + task.hex[:12],
            owner_seeds=(931, 932, 933),
            namespace_task=task,
        ) as resources,
    ):
        attest_offline_cli_guards()
        prepare_server_fixture(resources, output, commercial_product=True)
    print("Isolated bootstrap: commercial fixture prepared; no host port.", flush=True)


def host(container: str, output: Path) -> int:
    directory = output.resolve(strict=True)
    assert not (directory / "fixture").exists()
    info = json.loads(docker("inspect", container))[0]
    networks = info["NetworkSettings"]["Networks"]
    assert len(networks) == 1
    network = json.loads(docker("network", "inspect", next(iter(networks))))[0]
    task = target(info, network)
    suffix = task.hex[:12]
    name = "gmi-queue-app-" + suffix + "-0"
    receipt: dict[str, Any] = {
        "task": str(task),
        "container": container,
        "database_id": info["Id"],
        "network_id": network["Id"],
        "internal": True,
        "published_ports": 0,
        "live_provider_calls": 0,
        "production_operations": 0,
    }
    with (directory / "bootstrap-preflight.json").open("x", encoding="utf-8") as out:
        out.write(json.dumps(receipt, indent=2) + "\n")
    args = [
        "run",
        "--detach",
        "--name",
        name,
        "--label",
        "gmi.task=" + str(task),
        "--label",
        "gmi.slice=phase-6g-r6",
        "--network",
        "container:" + container,
        "--cpus=1",
        "--memory=1g",
        "--memory-swap=1g",
        "--pids-limit=128",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,size=256m,mode=1777",
    ]
    for part in ("src", "tools", "tests", "alembic", "alembic.ini", "pyproject.toml"):
        args += [
            "--mount",
            "type=bind,source="
            + str(BACKEND / part)
            + ",target=/opt/gml/backend/"
            + part
            + ",readonly",
        ]
    args += [
        "--mount",
        "type=bind,source="
        + str(BACKEND.parent / "frontend/src/test")
        + ",target=/opt/gml/frontend/src/test,readonly",
        "--mount",
        "type=bind,source=" + str(directory) + ",target=/run/gml-bootstrap",
        IMAGE,
        "python",
        "-X",
        "utf8",
        "-m",
        "tools.verification.product_queue_linux_bootstrap",
        "--namespace-task",
        str(task),
        "--output",
        "/run/gml-bootstrap/fixture",
    ]
    docker(*args)
    try:
        created = json.loads(docker("inspect", name))[0]
        assert created["Image"] == IMAGE
        assert created["Config"]["User"] == "10001:10001"
        config = created["HostConfig"]
        assert config["NetworkMode"] in {
            "container:" + info["Id"],
            "container:" + container,
        }
        assert config["ReadonlyRootfs"] and not config["Privileged"]
        assert config["NanoCpus"] == 1_000_000_000
        assert config["Memory"] == config["MemorySwap"] == 1024**3
        result = subprocess.run(
            ["docker", "wait", name],
            capture_output=True,
            encoding="utf-8",
            timeout=240,
            check=True,
        )
        return int(result.stdout.strip())
    finally:
        state = json.loads(docker("inspect", name))[0]["State"]
        if state["Running"]:
            docker("stop", "--time", "2", name)
        state = json.loads(docker("inspect", name))[0]["State"]
        receipt.update(exit=state["ExitCode"], oom=state["OOMKilled"], stopped=True)
        (directory / "bootstrap.log").write_text(
            docker("logs", name) + "\n", encoding="utf-8"
        )
        with (directory / "bootstrap-result.json").open("x", encoding="utf-8") as out:
            out.write(json.dumps(receipt, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--container")
    group.add_argument("--namespace-task", type=UUID)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.namespace_task is not None:
        child(args.namespace_task, args.output)
    else:
        raise SystemExit(host(args.container, args.output))


if __name__ == "__main__":
    main()
