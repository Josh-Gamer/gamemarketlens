"""Host-only container control for the isolated Linux queue verifier.

The measured application and HTTP/database client share only a task-owned
internal network. File messages contain bounded container actions, never inputs,
credentials or arbitrary commands. No Docker socket is mounted into containers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from typing import Any
from uuid import UUID

BACKEND = Path(__file__).resolve().parents[2]
IMAGE = "sha256:43ce58ef22422ae84d6bb1d8e6421be5522c1cc24dd6f42ea99e841649c6d282"
FAULTS = (
    "none",
    "load",
    "load_baseline",
    "load_timing",
    "sustained",
    "capacity",
    "capacity_locks",
    "lease_contention",
    "claim",
    "saved_original",
    "saved_news",
    "saved_commercial_target",
    "saved_commercial_comparisons",
    "commercial_dispatched",
    "commercial_target_dispatched",
    "commercial_running_expired",
    "commercial_target_timeout",
    "commercial_unstarted",
    "news_dispatched",
    "saved_strategy",
    "saved_language",
    "saved_collection",
    "saved_extension_collection",
    "completed_extension",
    "partial_extension",
    "terminal_partial",
    "terminal_failed",
    "cancelled_original",
    "model:JointExtractionContent",
)


def docker(*args: str, timeout: float = 45) -> str:
    return subprocess.check_output(
        ["docker", *args],
        encoding="utf-8",
        timeout=timeout,
        stderr=subprocess.STDOUT if args[0] == "logs" else None,
    ).strip()


class Controller:
    def __init__(
        self,
        container: str,
        directory: Path,
        cases: str = "base",
        source_image: str | None = None,
    ) -> None:
        self.source_image = source_image
        if source_image is not None:
            from tools.verification.product_queue_linux_snapshot import validate

            validate(BACKEND, IMAGE, source_image)
        assert cases in (
            "commercial_product_expired",
            "commercial_target_auth",
            "commercial_comparisons_auth",
            "commercial_target_timeout",
            "commercial_target",
            "commercial_comparisons",
            "commercial_uncertain",
            "commercial_target_uncertain",
            "commercial_phase_expired",
            "commercial_unsealed_expired",
            "commercial_running_expired",
            "commercial_unstarted_expired",
            "news_saved",
            "news_uncertain",
            "source_overlap",
            "model_4",
            "model_4_locks",
            "model_2",
            "model_3",
            "model_3_locks",
            "lease_contention",
            "base",
            "terminal_readback",
            "cancelled_original",
            "load",
            "load_baseline",
            "load_timing",
            "sustained",
            "sustained_2",
            "sustained_4",
            "sustained_6",
            "sustained_8",
            "checkpoints",
            "uncertain",
            "collection",
            "collection_auth",
            "original_auth",
            "extensions",
            "partial_extensions",
            "strategy_extension",
            "source_extension",
            "source_extension_auth",
            "translation_extension_auth",
            "strategy_extension_auth",
        )
        self.cases = cases
        info = json.loads(docker("inspect", container))[0]
        self.labels = info["Config"]["Labels"]
        self.suffix = UUID(self.labels["gmi.task"]).hex[:12]
        assert self.labels["gmi.slice"] == "phase-6g-r6"
        assert container == "gmi-r6-" + self.suffix and info["State"]["Running"]
        networks = info["NetworkSettings"]["Networks"]
        assert len(networks) == 1
        network = json.loads(docker("network", "inspect", next(iter(networks))))[0]
        assert network["Internal"] and network["Labels"] == self.labels
        self.container = container
        self.directory = directory.resolve(strict=True)
        assert (self.directory / "server-fixture.json").is_file()
        assert (self.directory / "driver-fixture.json").is_file()
        self.serial = 0
        self.app: str | None = None
        self.driver: str | None = None
        self.receipts: list[dict[str, Any]] = []

    def launch(
        self, name: str, module: str, *, driver: bool = False, fault: str = "none"
    ) -> None:
        args = [
            "run",
            "--detach",
            "--name",
            name,
            "--label",
            "gmi.task=" + self.labels["gmi.task"],
            "--label",
            "gmi.slice=phase-6g-r6",
            "--network",
            "container:" + self.container,
            "--cpus=1",
            "--memory=" + ("1g" if driver else "2g"),
            "--memory-swap=" + ("1g" if driver else "2g"),
            "--pids-limit=128",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,size=256m,mode=1777",
        ]
        parts = () if self.source_image else ("src", "tools", "tests", "alembic")
        for part in parts:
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
            + str(self.directory)
            + ",target=/run/gml-fixture"
            + ("" if driver else ",readonly"),
            self.source_image or IMAGE,
            "python",
            "-X",
            "utf8",
            "-m",
            module,
            "--fixture",
            "/run/gml-fixture" + ("" if driver else "/server-fixture.json"),
        ]
        if driver:
            args += ["--suffix", self.suffix, "--cases", self.cases]
        else:
            args += ["--fault", fault]
        docker(*args)
        info = json.loads(docker("inspect", name))[0]
        memory = (1 if driver else 2) * 1024**3
        assert info["HostConfig"]["NanoCpus"] == 1_000_000_000
        assert info["HostConfig"]["Memory"] == memory
        assert info["HostConfig"]["MemorySwap"] == memory
        assert info["Config"]["User"] == "10001:10001"

    def start(self, fault: str) -> dict[str, bool]:
        assert self.app is None and fault in FAULTS
        self.serial += 1
        self.app = "gmi-queue-app-" + self.suffix + "-" + str(self.serial)
        module = (
            "tools.verification.commercial_product_linux"
            if self.cases
            in (
                "commercial_product_expired",
                "commercial_target_auth",
                "commercial_comparisons_auth",
                "commercial_target_timeout",
                "commercial_target",
                "commercial_comparisons",
                "commercial_uncertain",
                "commercial_target_uncertain",
                "commercial_phase_expired",
                "commercial_unsealed_expired",
                "commercial_running_expired",
                "commercial_unstarted_expired",
            )
            else "tools.verification.c_product_linux"
            if self.cases in ("news_saved", "news_uncertain")
            else "tools.verification.product_queue_server"
        )
        self.launch(self.app, module, fault=fault)
        return {"started": True}

    def startup_state(self) -> dict[str, bool]:
        assert self.app is not None
        deadline = time.monotonic() + 4
        info = json.loads(docker("inspect", self.app, timeout=4))[0]
        running = info["State"]["Running"]
        assert isinstance(running, bool)
        if not running:
            return dict(running=False, fatal=True)
        remaining = deadline - time.monotonic()
        assert remaining > 0, "Container readiness inspection exceeded its bound."
        logs = docker("logs", "--tail", "40", self.app, timeout=remaining)
        fatal = any(
            message in logs
            for message in (
                "Application startup failed. Exiting.",
                "Error loading ASGI app.",
            )
        )
        return dict(running=True, fatal=fatal)

    def stop(self, *, kill: bool = False) -> dict[str, Any]:
        if self.app is None:
            return {"stopped": True}
        name = self.app
        info = json.loads(docker("inspect", name))[0]
        memory_peak, cpu_stat = None, None
        if info["State"]["Running"]:
            memory_peak = int(docker("exec", name, "cat", "/sys/fs/cgroup/memory.peak"))
            cpu_stat = {
                key: int(value)
                for key, value in (
                    line.split()
                    for line in docker(
                        "exec", name, "cat", "/sys/fs/cgroup/cpu.stat"
                    ).splitlines()
                )
            }
            docker(
                *(
                    ["kill", "--signal", "KILL", name]
                    if kill
                    else ["stop", "--time", "30", name]
                )
            )
        info = json.loads(docker("inspect", name))[0]
        assert not info["State"]["Running"] and not info["State"]["OOMKilled"]
        (self.directory / (name + ".log")).write_text(
            docker("logs", name) + "\n", encoding="utf-8"
        )
        receipt = dict(
            container=name,
            killed=kill,
            exit_code=info["State"]["ExitCode"],
            oom=False,
            stopped=True,
            memory_peak_bytes=memory_peak,
            cpu_stat=cpu_stat,
        )
        self.receipts.append(receipt)
        self.app = None
        return receipt

    def event(self, event: str) -> dict[str, bool]:
        assert self.app is not None
        assert event in (
            "claim_committed",
            "checkpoint_committed",
            "model_boundary",
            "renewal_gate",
        )
        logs = docker("logs", self.app)
        found = any(
            json.loads(line).get("event") == event
            for line in logs.splitlines()
            if line.startswith('{"event":')
        )
        return dict(observed=found)

    def run(self) -> int:
        self.driver = "gmi-queue-driver-" + self.suffix
        module = (
            "tools.verification.product_queue_load"
            if self.cases in ("load", "load_baseline", "load_timing")
            else "tools.verification.product_queue_linux"
        )
        sustained = self.cases in (
            "source_overlap",
            "model_4",
            "model_4_locks",
            "model_2",
            "model_3",
            "model_3_locks",
            "sustained",
            "sustained_2",
            "sustained_4",
            "sustained_6",
            "sustained_8",
        )
        if sustained:
            module = "tools.verification.product_queue_sustained"
        if self.cases == "lease_contention":
            module = "tools.verification.product_queue_lease"
        if self.cases == "news_saved":
            module = "tools.verification.c_product_linux"
        if self.cases == "news_uncertain":
            module = "tools.verification.c_product_uncertain"
        if self.cases in (
            "commercial_target",
            "commercial_comparisons",
            "commercial_target_auth",
            "commercial_comparisons_auth",
        ):
            module = "tools.verification.commercial_product_linux"
        if self.cases in (
            "commercial_uncertain",
            "commercial_target_uncertain",
            "commercial_phase_expired",
            "commercial_unsealed_expired",
            "commercial_unstarted_expired",
        ):
            module = "tools.verification.commercial_product_uncertain"
        if self.cases in ("commercial_running_expired", "commercial_target_timeout"):
            module = "tools.verification.commercial_product_live_expiry"
        if self.cases == "commercial_product_expired":
            module = "tools.verification.commercial_product_deadline"
        self.launch(self.driver, module, driver=True)
        deadline = time.monotonic() + (
            4200
            if self.cases == "commercial_product_expired"
            else 1200
            if sustained or self.cases in ("load", "load_baseline", "load_timing")
            else 600
        )
        sequence = 1
        try:
            while time.monotonic() < deadline:
                request_name = "control-request-" + str(sequence) + ".json"
                request = self.directory / request_name
                if request.exists():
                    raw = request.read_bytes()
                    assert len(raw) < 512
                    command = json.loads(raw)
                    assert command["sequence"] == sequence
                    assert set(command) == {"sequence", "action", "value"}
                    action, value = command["action"], command["value"]
                    if action == "start":
                        result = self.start(value)
                    elif action == "stop":
                        assert isinstance(value, bool)
                        result = self.stop(kill=value)
                    elif action == "event":
                        result = self.event(value)
                    elif action == "startup_state":
                        assert value is None
                        result = self.startup_state()
                    else:
                        raise AssertionError("Unexpected isolated control action.")
                    response_name = "control-response-" + str(sequence) + ".json"
                    destination = self.directory / response_name
                    temporary = destination.with_suffix(".tmp")
                    temporary.write_text(json.dumps(result), encoding="utf-8")
                    temporary.replace(destination)
                    sequence += 1
                info = json.loads(docker("inspect", self.driver))[0]
                if not info["State"]["Running"]:
                    assert not info["State"]["OOMKilled"]
                    exit_code = info["State"]["ExitCode"]
                    assert isinstance(exit_code, int)
                    return exit_code
                time.sleep(0.15)
            raise AssertionError("Bounded Linux lifecycle verifier timed out.")
        finally:
            info = json.loads(docker("inspect", self.driver))[0]
            if info["State"]["Running"]:
                docker("stop", "--time", "2", self.driver)
            stopped = json.loads(docker("inspect", self.driver))[0]
            assert not stopped["State"]["Running"]
            (self.directory / "linux-driver.log").write_text(
                docker("logs", self.driver) + "\n", encoding="utf-8"
            )
            self.stop()
            (self.directory / "linux-containers.json").write_text(
                json.dumps(
                    dict(
                        application=self.receipts,
                        driver_exit=stopped["State"]["ExitCode"],
                        driver_oom=stopped["State"]["OOMKilled"],
                        network_internal=True,
                        production_operations=0,
                        live_provider_calls=0,
                    ),
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )


def retire_network(container: str, completion_manifest: Path) -> dict[str, Any]:
    """Final lifecycle step, after independent readback and database shutdown.

    An ended marker confirms this batch will not be reused. Failed runs retain
    their containers. Successful fixtures can retire after logs are archived.
    """
    manifest_path = completion_manifest.resolve(strict=True)
    marker_bytes = manifest_path.read_bytes()
    marker = json.loads(marker_bytes)
    info = json.loads(docker("inspect", container))[0]
    labels = info["Config"]["Labels"]
    task = str(UUID(labels["gmi.task"]))
    suffix = UUID(task).hex[:12]
    if (
        labels != {"gmi.task": task, "gmi.slice": "phase-6g-r6"}
        or container != "gmi-r6-" + suffix
        or not manifest_path.name.endswith(suffix + "-manifest.json")
        or marker.get("stopped") is not True
        or type(marker.get("exit")) is not int
        or not marker.get("ended")
    ):
        raise ValueError("Completed task ownership is not established.")
    names = docker(
        "ps",
        "-a",
        "--filter",
        "label=gmi.task=" + task,
        "--format",
        "{{.Names}}",
    ).splitlines()
    if container not in names:
        raise ValueError("Task database is absent from its container inventory.")
    states = []
    for name in names:
        member = json.loads(docker("inspect", name))[0]
        state = member["State"]
        app_suffix = name.removeprefix("gmi-queue-app-" + suffix + "-")
        expected_name = name in (container, "gmi-queue-driver-" + suffix) or (
            name.startswith("gmi-queue-app-" + suffix + "-") and app_suffix.isdigit()
        )
        if (
            not expected_name
            or member["Config"]["Labels"] != labels
            or state["Status"] != "exited"
            or state["Running"]
        ):
            raise ValueError("A task container is still in use or has wrong ownership.")
        states.append(dict(name=name, id=member["Id"], state=state))
    name = "gmi-queue-net-" + suffix
    network = json.loads(docker("network", "inspect", name))[0]
    if (
        network["Name"] != name
        or network["Labels"] != labels
        or not network["Internal"]
        or network.get("Containers")
    ):
        raise ValueError("Network is in use or its ownership is unverified.")
    receipt = dict(
        task=task,
        completion_manifest=manifest_path.name,
        completion_sha256=hashlib.sha256(marker_bytes).hexdigest(),
        network=network,
        containers=states,
        containers_and_logs_retained=True,
    )
    destination = manifest_path.with_name(
        manifest_path.name.removesuffix("-manifest.json") + "-network-retirement.json"
    )
    # Exclusive creation preserves prior evidence and stops accidental repetition.
    with destination.open("x", encoding="utf-8") as output:
        output.write(json.dumps(receipt, indent=2) + "\n")
    docker("network", "rm", network["Id"])
    remaining = docker("network", "ls", "--format", "{{.ID}} {{.Name}}")
    if any(row.split()[-1] == name for row in remaining.splitlines()):
        raise RuntimeError("Network removal did not independently read back.")
    receipt["removed"] = True
    if marker["exit"] == 0:
        del receipt["containers_and_logs_retained"]
        receipt["fixture_retirement"] = {"state": "pending"}
    destination.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    if marker["exit"] == 0:
        from tools.verification.product_queue_retirement import (
            retire_successful_fixture,
        )

        retirement = retire_successful_fixture(
            states, container, labels, manifest_path, docker
        )
        receipt["fixture_retirement"] = retirement
        receipt["containers_and_logs_retained"] = not retirement["removed"]
        destination.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--retire-network", type=Path, metavar="COMPLETION_MANIFEST")
    parser.add_argument(
        "--cases",
        choices=(
            "commercial_product_expired",
            "commercial_target_auth",
            "commercial_comparisons_auth",
            "commercial_target_timeout",
            "commercial_target",
            "commercial_comparisons",
            "commercial_uncertain",
            "commercial_target_uncertain",
            "commercial_phase_expired",
            "commercial_unsealed_expired",
            "commercial_running_expired",
            "commercial_unstarted_expired",
            "news_saved",
            "news_uncertain",
            "source_overlap",
            "model_4",
            "model_4_locks",
            "model_2",
            "model_3",
            "model_3_locks",
            "lease_contention",
            "base",
            "terminal_readback",
            "cancelled_original",
            "load",
            "load_baseline",
            "load_timing",
            "sustained",
            "sustained_2",
            "sustained_4",
            "sustained_6",
            "sustained_8",
            "checkpoints",
            "uncertain",
            "collection",
            "collection_auth",
            "original_auth",
            "extensions",
            "partial_extensions",
            "strategy_extension",
            "source_extension",
            "source_extension_auth",
            "translation_extension_auth",
            "strategy_extension_auth",
        ),
        default="base",
    )
    parser.add_argument("--source-image")
    args = parser.parse_args()
    if args.retire_network is not None:
        if args.fixture is not None or args.source_image is not None:
            parser.error("Network retirement cannot run alongside a workload.")
        retire_network(args.container, args.retire_network)
        return
    if args.fixture is None:
        parser.error("A workload requires --fixture.")
    raise SystemExit(
        Controller(args.container, args.fixture, args.cases, args.source_image).run()
    )


if __name__ == "__main__":
    main()
