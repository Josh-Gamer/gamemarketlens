"""Successful fixture disposal never consumes shared storage or failure evidence."""

import json
from pathlib import Path
from typing import Any

import pytest

from tools.verification.product_queue_retirement import retire_successful_fixture


@pytest.mark.parametrize(
    "condition",
    ["clean", "shared", "named", "diagnostic", "changed_label", "nonzero", "conflict"],
)
def test_ended_fixture_artifacts(tmp_path: Path, condition: str) -> None:
    cid, volume = "a" * 64, "b" * 64
    labels = {"gmi.task": "example", "gmi.slice": "phase-6g-r6"}
    name = "gmi-r6-example"
    manifest = tmp_path / "ended-manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    removed: list[str] = []
    archive = tmp_path / (name + "-" + cid[:12] + ".log")
    if condition == "conflict":
        archive.write_text("previous evidence", encoding="utf-8")
    info: dict[str, Any] = {
        "Id": cid,
        "Name": "/" + name,
        "Config": {"Labels": {} if condition == "changed_label" else labels},
        "State": {
            "Status": "exited",
            "ExitCode": int(condition == "nonzero"),
            "OOMKilled": False,
        },
        "Mounts": [
            {"Type": "volume", "Destination": "/var/lib/postgresql", "Name": volume}
        ],
    }

    def docker(*args: str) -> str:
        if args[0] == "inspect":
            return json.dumps([info])
        if args[:2] == ("volume", "inspect"):
            tags = {} if condition == "named" else {"com.docker.volume.anonymous": ""}
            return json.dumps([{"Name": volume, "Driver": "local", "Labels": tags}])
        if args[0] == "ps" and "--filter" in args:
            return cid + ("\nother" if condition == "shared" else "")
        if args[0] == "logs":
            return "ERROR: protected diagnostic" if condition == "diagnostic" else "ok"
        if args[:2] in (("container", "rm"), ("volume", "rm")):
            assert archive.read_text(encoding="utf-8") == "ok\n"
            removed.append(args[-1])
            return args[-1]
        if args[0] == "ps" or args[:2] == ("volume", "ls"):
            return ""
        raise AssertionError(args)

    members = [{"id": cid, "name": name}]
    if condition == "conflict":
        with pytest.raises(ValueError, match="archive differs"):
            retire_successful_fixture(members, name, labels, manifest, docker)
        assert archive.read_text(encoding="utf-8") == "previous evidence"
    else:
        result = retire_successful_fixture(members, name, labels, manifest, docker)
        assert result["removed"] == ([cid] if condition == "clean" else [])
    assert removed == ([cid, volume] if condition == "clean" else [])
