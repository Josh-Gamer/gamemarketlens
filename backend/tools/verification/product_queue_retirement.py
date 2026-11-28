"""Retire successful, stopped queue fixtures after preserving their diagnostics."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

_DIAGNOSTIC = re.compile(
    r"(?im)\b(?:ERROR|PANIC|FATAL|STATEMENT|DETAIL|CONTEXT):|"
    r"postgres(?:ql)?://|\bBearer\s+\S+|(?:password|api[_-]?key)\s*[:=]"
)


def retire_successful_fixture(
    states: list[dict[str, Any]],
    database: str,
    labels: dict[str, str],
    manifest: Path,
    docker: Callable[..., str],
) -> dict[str, Any]:
    """The caller has verified the ended manifest, task members and empty network."""
    archived: dict[str, str] = {}
    volumes: list[str] = []
    members = sorted(states, key=lambda member: member["name"] == database)
    for member in members:
        cid = member["id"]
        if not re.fullmatch(r"[0-9a-f]{64}", cid):
            raise ValueError("Expected an immutable container ID.")
        info = json.loads(docker("inspect", cid))[0]
        state = info["State"]
        if (
            info["Id"] != cid
            or info["Name"] != "/" + member["name"]
            or info["Config"]["Labels"] != labels
            or state["Status"] != "exited"
            or state["ExitCode"] != 0
            or state["OOMKilled"]
        ):
            return {"removed": [], "retained_reason": "status_or_ownership"}
        for mount in info["Mounts"]:
            if mount["Type"] != "volume":
                continue
            name = mount["Name"]
            if (
                member["name"] != database
                or mount["Destination"]
                not in ("/var/lib/postgresql", "/var/lib/postgresql/data")
                or not re.fullmatch(r"[0-9a-f]{64}", name)
            ):
                return {"removed": [], "retained_reason": "unverified_volume"}
            volume = json.loads(docker("volume", "inspect", name))[0]
            holders = docker("ps", "-aq", "--no-trunc", "--filter", "volume=" + name)
            if (
                volume["Name"] != name
                or volume["Driver"] != "local"
                or "com.docker.volume.anonymous" not in (volume["Labels"] or {})
                or holders.splitlines() != [cid]
            ):
                return {"removed": [], "retained_reason": "unverified_volume"}
            volumes.append(name)
        log = docker("logs", cid) + "\n"
        if _DIAGNOSTIC.search(log):
            return {"removed": [], "retained_reason": "preserve_diagnostics"}
        path = manifest.with_name(member["name"] + "-" + cid[:12] + ".log")
        content = log.encode("utf-8")
        if not path.exists():
            with path.open("xb") as output:
                output.write(content)
        if path.read_bytes() != content:
            raise ValueError("Retirement archive differs from the observed log.")
        archived[cid] = hashlib.sha256(content).hexdigest()

    # Write the exact plan before any irreversible operation. Docker itself
    # refuses to remove restarted containers and volumes acquired by new users.
    plan = manifest.with_name(manifest.stem + "-disposal.jsonl")
    with plan.open("x", encoding="utf-8") as ledger:
        ledger.write(
            json.dumps({"log_sha256": archived, "anonymous_volumes": volumes}) + "\n"
        )
        ledger.flush()
        for cid in archived:
            if docker("container", "rm", cid) != cid:
                raise RuntimeError("Unexpected container retirement result.")
            ledger.write(json.dumps({"removed_container": cid}) + "\n")
            ledger.flush()
        for name in volumes:
            if docker("volume", "rm", name) != name:
                raise RuntimeError("Unexpected volume retirement result.")
            ledger.write(json.dumps({"removed_volume": name}) + "\n")
            ledger.flush()
    if set(archived).intersection(docker("ps", "-aq", "--no-trunc").splitlines()):
        raise RuntimeError("Retired container still present.")
    if set(volumes).intersection(docker("volume", "ls", "-q").splitlines()):
        raise RuntimeError("Retired volume still present.")
    return {"removed": list(archived), "volumes": volumes, "archive": plan.name}
