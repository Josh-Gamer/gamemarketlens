"""Pure-stdlib scheduler and receipt checks, usable before installing pytest."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from typing import Any

COMPARISON_GROUPS = (2, 4, 6, 8)
TRIAL_GROUPS = tuple(sorted((*COMPARISON_GROUPS, 3)))
PUSH_GROUPS = 2
MAX_PLAN_BYTES = 4096
LAYOUT_FIELDS = {
    "sha",
    "environment",
    "parts",
    "suite",
    "modules",
    "groups",
    "collection_skips",
}


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate CI key.")
    return value


def _object(text: object) -> dict[str, object]:
    if not isinstance(text, str) or len(text.encode()) > MAX_PLAN_BYTES:
        raise ValueError("Missing or oversized pytest input.")
    value = json.loads(text, object_pairs_hook=_unique)
    if not isinstance(value, dict):
        raise ValueError("Expected a pytest object.")
    return value


def _count(value: object) -> int:
    if not isinstance(value, str) or not re.fullmatch(
        r"[1-9][0-9]*:[0-9a-f]{64}", value
    ):
        raise ValueError("Invalid test manifest.")
    return int(value.partition(":")[0])


def _groups(layout: dict[str, object], sha: str, parts: int) -> list[str]:
    groups = layout.get("groups")
    skips = layout.get("collection_skips")
    env = layout.get("environment")
    if (
        not re.fullmatch(r"[0-9a-f]{40}", sha)
        or layout.get("sha") != sha
        or not isinstance(env, str)
        or not re.fullmatch(r"[0-9a-f]{64}", env)
        or type(layout.get("parts")) is not int
        or layout["parts"] != parts
        or not isinstance(groups, list)
        or len(groups) != parts
        or not isinstance(skips, str)
        or not re.fullmatch(r"[0-9]+:[0-9a-f]{64}", skips)
    ):
        raise ValueError("Invalid pytest inventory or commit binding.")
    count = _count(layout.get("suite"))
    if (
        sum(map(_count, groups)) != count
        or len(set(groups)) != parts
        or not parts <= _count(layout.get("modules")) <= count
        or (parts == 1 and groups != [layout["suite"]])
    ):
        raise ValueError("Distinct groups must cover the complete suite.")
    return groups


def read_plan(text: str, sha: str) -> dict[str, object]:
    plan = _object(text)
    parts = plan.get("parts")
    if type(parts) is not int or parts not in TRIAL_GROUPS:
        raise ValueError("Unsupported trial size.")
    groups = _groups(plan, sha, parts)
    outcomes = plan.get("outcomes")
    bits = plan.get("bits")
    reference = plan.get("reference")
    if (
        set(plan) != LAYOUT_FIELDS | {"bits", "outcomes", "reference"}
        or not isinstance(reference, str)
        or not re.fullmatch(r"[0-9a-f]{64}", reference)
        or not isinstance(outcomes, list)
        or len(outcomes) != parts
        or list(map(_count, outcomes)) != list(map(_count, groups))
        or not isinstance(bits, str)
        or not re.fullmatch(r"[1-9a-f][0-9a-f]*", bits)
    ):
        raise ValueError("Invalid measured plan or outcome manifests.")
    width = (parts - 1).bit_length()
    modules = _count(plan["modules"])
    bitmap = int(bits, 16)
    if bitmap.bit_length() > width * modules:
        raise ValueError("Invalid module bitmap.")
    # Check encoded slots only. Never loop over an untrusted module count.
    mask = (1 << width) - 1
    if any(
        ((bitmap >> pos) & mask) >= parts
        for pos in range(0, bitmap.bit_length(), width)
    ):
        raise ValueError("Unknown group in measured plan.")
    return plan


def indices(sha: str, text: str, *, current: bool) -> list[int]:
    if current:
        if text or PUSH_GROUPS not in TRIAL_GROUPS:
            raise ValueError("Unexpected push partition.")
        return list(range(PUSH_GROUPS))
    if not text:
        return [0]
    return list(range(int(str(read_plan(text, sha)["parts"]))))


def verify_pytest_groups(
    jobs: Mapping[str, object],
    sha: str,
    plan: str,
    *,
    current: bool = False,
    docs: bool = False,
) -> None:
    job = jobs.get("backend_peer")
    if not isinstance(job, dict):
        raise ValueError("Missing pytest job.")
    outputs = job.get("outputs")
    if docs:
        if current or plan or job.get("result") != "skipped" or outputs:
            raise ValueError("Unexpected pytest result for documentation.")
        return
    if job.get("result") != "success" or not isinstance(outputs, dict):
        raise ValueError("Every required pytest job must succeed.")
    expected = indices(sha, plan, current=current)
    if {key for key, value in outputs.items() if value != ""} != {
        f"receipt{i}" for i in expected
    }:
        raise ValueError("Missing or unexpected pytest receipt.")
    baseline = read_plan(plan, sha) if plan else {}
    layout = {key: baseline[key] for key in LAYOUT_FIELDS} if baseline else {}
    mode = "push" if current else "trial" if plan else "serial"
    for index in expected:
        item = _object(outputs[f"receipt{index}"])
        inventory = item.get("inventory")
        if not isinstance(inventory, dict) or set(inventory) != LAYOUT_FIELDS:
            raise ValueError("Missing pytest inventory.")
        groups = _groups(inventory, sha, len(expected))
        if not layout:
            layout = inventory
        outcome = item.get("outcome")
        outcomes = baseline.get("outcomes")
        if (
            item.get("mode") != mode
            or type(item.get("group")) is not int
            or item["group"] != index
            or item.get("plan") != hashlib.sha256(plan.encode()).hexdigest()
            or layout != inventory
            or item.get("coverage") != groups[index]
            or _count(outcome) != _count(groups[index])
            or (isinstance(outcomes, list) and outcomes[index] != outcome)
        ):
            raise ValueError("Mismatched pytest inventory, selection or results.")
    if plan:
        trial = {
            "sha": sha,
            "run": os.environ.get("GITHUB_RUN_ID", "local"),
            "attempt": os.environ.get("GITHUB_RUN_ATTEMPT", "local"),
            "parts": len(expected),
            "reference": baseline["reference"],
            "plan": hashlib.sha256(plan.encode()).hexdigest(),
        }
        print("GMI verified pytest trial " + json.dumps(trial, sort_keys=True))


def reference_id(facts: Mapping[str, object]) -> str:
    data = json.dumps(facts, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def _serial_index(sha: str, serial: str) -> tuple[dict[str, object], dict[str, object]]:
    index = _object(serial)
    facts = index.get("facts")
    plans = index.get("plans")
    if (
        not isinstance(facts, dict)
        or not isinstance(plans, dict)
        or not re.fullmatch(r"[0-9a-f]{40}", sha)
        or facts.get("sha") != sha
        or not re.fullmatch(r"[1-9][0-9]*", str(facts.get("run")))
        or facts.get("attempt") != "1"
        or _count(facts.get("suite")) != _count(facts.get("outcomes"))
    ):
        raise ValueError("Missing or unbound hosted serial reference.")
    return facts, plans


def check_serial_index(sha: str, plan: str, serial: str) -> int:
    """Return the group count bound to the exact plan and independent serial log."""
    if not plan and not serial:
        return 1
    if not plan or not serial:
        raise ValueError("Supply both the partition and its serial index.")
    facts, plans = _serial_index(sha, serial)
    selected = read_plan(plan, sha)
    digest = hashlib.sha256(plan.encode()).hexdigest()
    if (
        selected["reference"] != reference_id(facts)
        or plans.get(str(selected["parts"])) != digest
        or any(
            facts.get(key) != selected[key]
            for key in ("environment", "suite", "collection_skips")
        )
    ):
        raise ValueError("Partition does not match the serial index.")
    return int(str(selected["parts"]))


def verify_comparison(
    sha: str, serial: str, trials: Sequence[str]
) -> dict[str, tuple[str, int]]:
    """Compare one successful serial index and successful final-gate records offline."""
    facts, plans = _serial_index(sha, serial)
    reference = reference_id(facts)
    seen: set[int] = set()
    runs = {str(facts["run"]): (str(facts["attempt"]), 1)}
    for text in trials:
        item = _object(text)
        parts = item.get("parts")
        digest = item.get("plan")
        run = str(item.get("run"))
        attempt = str(item.get("attempt"))
        if (
            item.get("sha") != sha
            or run in runs
            or not re.fullmatch(r"[1-9][0-9]*", run)
            or not re.fullmatch(r"[1-9][0-9]*", attempt)
            or type(parts) is not int
            or parts not in COMPARISON_GROUPS
            or parts in seen
            or item.get("reference") != reference
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or plans.get(str(parts)) != digest
        ):
            raise ValueError("Duplicate or mismatched comparison trial.")
        runs[run] = (attempt, parts)
        seen.add(parts)
    if seen != set(COMPARISON_GROUPS):
        raise ValueError("Missing comparison trial.")
    return runs


def _seconds(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("Invalid CI seconds.")
    return value


def _metrics(key: str, run: dict[str, Any], parts: int) -> dict[str, object]:
    """Use UTC seconds and actual job spans. Readiness delay is not queue time."""
    created = _seconds(run["created_s"])
    groups = [f"group{i}" for i in range(parts)]
    peers = ["backend", "frontend", *groups]
    jobs = run["jobs"]
    names = {
        "preflight": "Verify predecessor CI",
        "backend": "Backend offline checks",
        "frontend": "Frontend and extension checks",
        **{group: f"Backend pytest group {i}" for i, group in enumerate(groups, 1)},
        "verify": "Required offline checks",
    }
    if not isinstance(jobs, dict) or set(jobs) != set(names):
        raise ValueError("Incomplete job inventory.")
    seen_ids: set[int] = set()
    durations = {}
    waits = {}
    queues: dict[str, int | None] = {}
    ends: dict[str, int] = {}
    for name in ("preflight", *peers, "verify"):
        job = jobs[name]
        identity = job.get("id")
        if (
            type(identity) is not int
            or identity <= 0
            or identity in seen_ids
            or job.get("name") != names[name]
            or job.get("labels") != ["ubuntu-24.04"]
            or str(job.get("run")) != key
            or str(job.get("attempt")) != str(run["attempt"])
            or job.get("sha") != run["sha"]
        ):
            raise ValueError("Mismatched job binding.")
        seen_ids.add(identity)
        start = _seconds(job["start_s"])
        end = _seconds(job["end_s"])
        ready = ends.get("preflight", created)
        if name == "verify":
            ready = max(ends.values())
        if job["conclusion"] != "success" or not ready <= start <= end:
            raise ValueError("Invalid job outcome or chronology.")
        durations[name] = end - start
        waits[name] = start - ready
        queue = job.get("queue_s")
        queues[name] = None if queue is None else _seconds(queue)
        ends[name] = end
    spans = [durations[name] for name in groups]
    usage = run.get("usage_s")
    return {
        "trigger_to_green_s": ends["verify"] - created,
        "first_start_to_green_s": ends["verify"] - jobs["preflight"]["start_s"],
        "ready_to_start_s": waits,
        "reported_queue_s": queues,
        "job_s": durations,
        "job_total_s": sum(durations.values()),
        "runner_usage_s": None if usage is None else _seconds(usage),
        "slowest_group_s": max(spans),
        "spread_s": max(spans) - min(spans),
    }


def timing_snapshot(serial: str, chunks: Sequence[str]) -> dict[str, object]:
    """Accept only the complete set of reviewed module rows."""
    facts = _object(serial)["facts"]
    if not isinstance(facts, dict):
        raise ValueError("Missing serial facts.")
    reference = reference_id(facts)
    rows: dict[str, list[int]] = {}
    for text in chunks:
        chunk = _object(text)
        batch = chunk.get("milliseconds")
        if chunk.get("reference") != reference or not isinstance(batch, dict):
            raise ValueError("Mixed serial timings.")
        for name, row in batch.items():
            if (
                name in rows
                or not isinstance(row, list)
                or len(row) != 2
                or not all(type(n) is int and 0 < n <= 10**9 for n in row)
            ):
                raise ValueError("Bad or duplicate module timing.")
            rows[name] = row
    result: dict[str, object] = {"sha": facts["sha"], "milliseconds": rows}
    if (
        sum(row[0] for row in rows.values()) != _count(facts["suite"])
        or reference_id(result) != facts["timings"]
    ):
        raise ValueError("Incomplete or changed module timings.")
    result["timings"] = reference_id(result)
    return result


def comparison_summary(data: dict[str, Any]) -> dict[str, object]:
    """Offline only. Supply successful log records and normalized Actions metadata."""
    serial = json.dumps(data["serial"])
    trials = [json.dumps(row) for row in data["trials"]]
    chunks = [json.dumps(row) for row in data["timings"]]
    expected = verify_comparison(data["sha"], serial, trials)
    snapshot = timing_snapshot(serial, chunks)
    runs = data["runs"]
    if not isinstance(runs, dict) or set(runs) != set(expected):
        raise ValueError("Missing or unexpected Actions run.")
    metrics = {}
    for key, (attempt, parts) in expected.items():
        run = runs[key]
        if (
            run["sha"] != data["sha"]
            # A rerun retains the original created_at. Keep its gate result,
            # but exclude that run from the trigger-to-green comparison.
            or attempt != "1"
            or str(run["attempt"]) != attempt
            or run["conclusion"] != "success"
            or run["branch"] != "main"
            or run["event"] != "workflow_dispatch"
            or run["runner"] != "ubuntu-24.04"
        ):
            raise ValueError("Wrong attempt, status, runner or candidate.")
        metrics[str(parts)] = {
            "run": key,
            "attempt": attempt,
            **_metrics(key, run, parts),
        }
    return {"metrics": metrics, "snapshot": snapshot}


if __name__ == "__main__":
    # No Actions permissions, network, artifacts or automatic changes to scheduling.
    try:
        result = comparison_summary(json.load(sys.stdin, object_pairs_hook=_unique))
        print(json.dumps(result, sort_keys=True))
    except (KeyError, TypeError, ValueError, AttributeError):
        raise SystemExit("Incomplete or mismatched CI comparison.") from None
