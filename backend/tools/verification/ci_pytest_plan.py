"""Pure-stdlib scheduler and receipt checks, usable before installing pytest."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from statistics import median
from typing import Any

from tools.verification.ci_pytest_cases import (
    MAX_RECEIPT_BYTES,
    assign,
    audit,
    balanced_bits,
    coverage,
    fingerprint,
    positions,
    results,
)

COMPARISON_GROUPS = (2, 4, 6, 8)
TRIAL_GROUPS = tuple(sorted((*COMPARISON_GROUPS, 3)))
PUSH_GROUPS = 8
REFERENCE_GROUPS = 2
MAX_PLAN_BYTES = 4096
BASE_KEYS = ("sha", "suite", "modules", "collection_skips", "environment")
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


def _object(text: object, limit: int = MAX_PLAN_BYTES) -> dict[str, Any]:
    if not isinstance(text, str) or len(text.encode()) > limit:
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
    keys = LAYOUT_FIELDS | {"bits", "outcomes", "reference"}
    if plan.get("basis") in ("paired", "serial"):
        keys = keys | {"basis"}
    if (
        set(plan) != keys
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


def automatic_parts(*, push: bool) -> int:
    """Keep manual collection and archived paired baselines independent of push."""
    return PUSH_GROUPS if push else REFERENCE_GROUPS


def indices(sha: str, text: str, *, current: bool, push: bool = False) -> list[int]:
    if push and not current:
        raise ValueError("Push jobs require the automatic pytest partition.")
    if current:
        parts = automatic_parts(push=push)
        if text or parts not in COMPARISON_GROUPS:
            raise ValueError("Unexpected push partition.")
        return list(range(parts))
    if not text:
        return [0]
    return list(range(int(str(read_plan(text, sha)["parts"]))))


def verify_pytest_groups(
    jobs: Mapping[str, object],
    sha: str,
    plan: str,
    *,
    current: bool = False,
    push: bool = False,
    docs: bool = False,
    collection: str | None = None,
    scope: str = "business:all:true",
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
    expected = indices(sha, plan, current=current, push=push)
    if {key for key, value in outputs.items() if value != ""} != {
        f"receipt{i}" for i in expected
    }:
        raise ValueError("Missing or unexpected pytest receipt.")
    receipts = [_object(outputs[f"receipt{i}"], MAX_RECEIPT_BYTES) for i in expected]
    if not collection:
        raise ValueError("Missing independent collection.")
    full = _object(collection, MAX_RECEIPT_BYTES)
    run = os.environ.get("GITHUB_RUN_ID", "local")
    joined, ms = _replay_groups(sha, receipts, full, run, plan, current, push=push)
    if full.get("expected_outcomes") != results(joined):
        raise ValueError("Unexpected hosted pytest outcomes or skips.")
    if not plan:
        if not current or len(expected) == REFERENCE_GROUPS:
            _verified_reference(full, receipts, joined, ms, scope)
        return
    index_text = os.environ.get("CI_PYTEST_INDEX", "")
    check_reference_index(sha, plan, index_text)
    facts, _ = _reference_index(sha, index_text)
    _check_collection(facts, full)
    if results(joined) != facts["outcomes"] or scope != "business:all:true":
        raise ValueError("Indexed trial differs from actual reports.")
    trial = {
        "sha": sha,
        "run": run,
        "attempt": os.environ.get("GITHUB_RUN_ATTEMPT", "local"),
        "parts": len(expected),
        "reference": reference_id(facts),
        "plan": hashlib.sha256(plan.encode()).hexdigest(),
        "receipts": fingerprint(receipts),
        "collection": fingerprint(full),
        "outcomes": results(joined),
        "scope": scope,
    }
    print("GMI verified pytest trial " + json.dumps(trial, sort_keys=True))


def _check_collection(facts: Mapping[str, Any], full: dict[str, Any]) -> None:
    # Bind the entire unfiltered inventory including sizes, skips, module order
    # and the default bitmap. Only the independent collector's run ID changes.
    if fingerprint({**full, "run": facts["run"]}) != facts["collection"] or any(
        full[k] != facts[k] for k in (*BASE_KEYS, "timing_order")
    ):
        raise ValueError("Archived collection differs from independent baseline.")


def _replay_groups(
    sha: str,
    receipts: list[dict[str, Any]],
    full: dict[str, Any],
    run: str,
    plan: str,
    current: bool,
    *,
    push: bool = False,
) -> tuple[dict[int, list[str]], list[int]]:
    """Apply the same strict receipt checks in the hosted gate and offline replay."""
    expected = indices(sha, plan, current=current, push=push)
    if len(receipts) != len(expected):
        raise ValueError("Unexpected receipt count.")
    baseline = read_plan(plan, sha) if plan else {}
    layout = {key: baseline[key] for key in LAYOUT_FIELDS} if baseline else {}
    mode = "current" if current else "trial" if plan else "serial"
    for index, item in enumerate(receipts):
        inventory = item.get("inventory")
        if not isinstance(inventory, dict) or set(inventory) != LAYOUT_FIELDS:
            raise ValueError("Missing pytest inventory.")
        groups = _groups(inventory, sha, len(expected))
        if current and groups != full.get("default_groups"):
            raise ValueError("Current groups differ from independent collection.")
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
    bits = int(str(baseline["bits"] if plan else full["default_bits"]), 16)
    joined, ms = audit(full, receipts, run, bits if plan or current else 0)
    if any(
        (mode != "serial" and item["outcome"] != item["cases"]["results"])
        or (plan and item["coverage"] != item["cases"]["started"])
        for item in receipts
    ):
        raise ValueError("Indexed trial differs from actual reports.")
    return joined, ms


def _verified_reference(
    full: dict[str, Any],
    receipts: list[dict[str, Any]],
    joined: dict[int, list[str]],
    ms: list[int],
    scope: str,
) -> None:
    """Emit plans only after all group and independent collection checks succeed."""
    sizes: list[int] = full["sizes"]
    basis = "serial" if len(receipts) == 1 else "paired"
    facts = {
        **{k: full[k] for k in BASE_KEYS},
        "basis": basis,
        "run": full["run"],
        "scope": scope,
        "attempt": os.environ.get("GITHUB_RUN_ATTEMPT", "local"),
        "receipts": fingerprint(receipts),
        "collection": fingerprint(full),
        "outcomes": results(joined),
        "timing_order": full["timing_order"],
        "timings": fingerprint({"sizes": sizes, "ms": ms}),
    }
    if basis == "serial":
        # Retain the legacy serial node ID / phase digest alongside ordinals.
        facts["node_outcomes"] = receipts[0]["outcome"]
    plans = _reference_plans(facts, sizes, joined, ms)
    hashes = {}
    for parts, text in plans.items():
        hashes[str(parts)] = hashlib.sha256(text.encode()).hexdigest()
        print(f"GMI measured {parts}-group partition " + text)
    index = {"facts": facts, "plans": hashes}
    print(f"GMI {basis} comparison index " + json.dumps(index, sort_keys=True))


def _reference_plans(
    facts: Mapping[str, Any],
    sizes: list[int],
    joined: dict[int, list[str]],
    ms: list[int],
) -> dict[int, str]:
    """Build candidate allocations only from the audited baseline."""
    reference = reference_id(facts)
    names = [f"{i:010d}" for i in range(len(ms))]
    weights = {name: float(t) for name, t in zip(names, ms, strict=True)}
    ranges = positions(sizes)
    plans = {}
    for parts in TRIAL_GROUPS:
        if len(ms) < parts:
            continue
        bits = balanced_bits(names, weights, parts)
        groups = [
            [i for module in slot for i in ranges[module]]
            for slot in assign(sizes, bits, parts)
        ]
        candidate = {
            **{k: facts[k] for k in BASE_KEYS},
            "basis": facts["basis"],
            "reference": reference,
            "parts": parts,
            "bits": format(bits, "x"),
            "groups": [coverage(group) for group in groups],
            "outcomes": [results({i: joined[i] for i in group}) for group in groups],
        }
        text = json.dumps(candidate, separators=(",", ":"))
        read_plan(text, facts["sha"])
        plans[parts] = text
    return plans


def reference_id(facts: Mapping[str, object]) -> str:
    return fingerprint(facts)


def _reference_index(
    sha: str, text: str
) -> tuple[dict[str, object], dict[str, object]]:
    index = _object(text)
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
        or facts.get("basis") not in ("paired", "serial")
        or not isinstance(facts.get("run"), str)
    ):
        raise ValueError("Missing or unbound hosted reference.")
    checks = ("collection", "receipts", "timings", "environment", "timing_order")
    for key in checks:
        if not re.fullmatch(r"[0-9a-f]{64}", str(facts.get(key))):
            raise ValueError("Missing reference evidence.")
    if not re.fullmatch(
        r"business:(none:false|all:(true|false)|reports:true)", str(facts.get("scope"))
    ):
        raise ValueError("Invalid reference scope.")
    if (
        _count(facts.get("modules")) > _count(facts["suite"])
        or not re.fullmatch(r"[0-9]+:[0-9a-f]{64}", str(facts.get("collection_skips")))
        or (
            facts["basis"] == "serial"
            and (
                facts["scope"] != "business:all:true"
                or _count(facts.get("node_outcomes")) != _count(facts["suite"])
            )
        )
    ):
        raise ValueError("Invalid reference inventory.")
    return facts, plans


def check_reference_index(sha: str, plan: str, index: str) -> int:
    """Bind a plan to an independently verified two-group or serial reference."""
    if not plan and not index:
        return 1
    if not plan or not index:
        raise ValueError("Supply both the partition and its reference index.")
    facts, plans = _reference_index(sha, index)
    selected = read_plan(plan, sha)
    digest = hashlib.sha256(plan.encode()).hexdigest()
    if (
        facts["run"] == os.environ.get("GITHUB_RUN_ID")
        or selected["reference"] != reference_id(facts)
        or selected.get("basis") != facts["basis"]
        or plans.get(str(selected["parts"])) != digest
        or any(facts.get(key) != selected[key] for key in BASE_KEYS)
    ):
        raise ValueError("Partition does not match the reference index.")
    return int(str(selected["parts"]))


def verify_comparison(
    sha: str, serial: str, trials: Sequence[str]
) -> dict[str, tuple[str, int]]:
    """Compare one successful reference and successful final-gate records offline."""
    facts, plans = _reference_index(sha, serial)
    reference = reference_id(facts)
    paired = facts.get("basis") == "paired"
    full = facts.get("scope") == "business:all:true"
    seen = {2} if paired and full else set()
    runs = {str(facts["run"]): (str(facts["attempt"]), 2 if paired else 1)}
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
        if (
            item.get("outcomes") != facts["outcomes"]
            or item.get("scope") != "business:all:true"
            or any(
                not re.fullmatch(r"[0-9a-f]{64}", str(item.get(k)))
                for k in ("collection", "receipts")
            )
        ):
            raise ValueError("Incomplete or inconsistent trial evidence.")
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
        "spread_fraction_of_slowest": (
            (max(spans) - min(spans)) / max(spans) if max(spans) else None
        ),
    }


def timing_snapshot(serial: str, chunks: Sequence[str]) -> dict[str, object]:
    """Accept only the complete set of reviewed module rows."""
    facts = _object(serial)["facts"]
    if not isinstance(facts, dict):
        raise ValueError("Missing timing facts.")
    # Older hosted serial logs remain placement data. The reference gate
    # separately requires the complete current evidence format.
    historical = "basis" not in facts
    rows: dict[str, list[int]] = {}
    for text in chunks:
        chunk = _object(text)
        batch = chunk.get("milliseconds")
        if not isinstance(batch, dict):
            raise ValueError("Missing module timings.")
        if historical:
            if chunk.get("reference") != reference_id(facts):
                raise ValueError("Mixed historical timings.")
        elif chunk.get("sha") != facts["sha"] or chunk.get("run") != facts["run"]:
            raise ValueError("Mixed reference timings.")
        for name, row in batch.items():
            if (
                name in rows
                or not isinstance(row, list)
                or len(row) != 2
                or not all(type(n) is int and 0 < n <= 10**9 for n in row)
            ):
                raise ValueError("Bad or duplicate module timing.")
            rows[name] = row
    if historical:
        saved: dict[str, object] = {"sha": facts["sha"], "milliseconds": rows}
        if reference_id(saved) != facts["timings"] or sum(
            row[0] for row in rows.values()
        ) != _count(facts["suite"]):
            raise ValueError("Historical timing mismatch.")
        # Verify the historical digest before replacing any original labels.
        # A reviewed snapshot may already contain the opaque module keys.
        opaque = {
            (name if re.fullmatch("[0-9a-f]{64}", name) else fingerprint(name)): row
            for name, row in rows.items()
        }
        if len(opaque) != len(rows):
            raise ValueError("Mixed duplicate historical module labels.")
        saved["milliseconds"] = opaque
        saved["timings"] = reference_id(saved)
        return saved
    ordered = sorted(rows)
    labels = [name[9:] for name in ordered]
    if (
        len(ordered) != _count(facts["modules"])
        or len(set(labels)) != len(ordered)
        or fingerprint(labels) != facts["timing_order"]
        or not all(
            name.startswith(f"{i:08d}-") and re.fullmatch("[a-f0-9]{64}", name[9:])
            for i, name in enumerate(ordered)
        )
    ):
        raise ValueError("Wrong modules for reference timings.")
    result: dict[str, object] = {
        "sha": facts["sha"],
        "milliseconds": {name[9:]: rows[name] for name in ordered},
    }
    digest = fingerprint(
        {
            "sizes": [rows[name][0] for name in ordered],
            "ms": [rows[name][1] for name in ordered],
        }
    )
    if (
        sum(row[0] for row in rows.values()) != _count(facts["suite"])
        or digest != facts["timings"]
    ):
        raise ValueError("Incomplete or changed module timings.")
    result["timings"] = reference_id(result)
    return result


def _verify_archived_run(
    key: str,
    run: dict[str, Any],
    binding: dict[str, Any],
    parts: int,
    facts: Mapping[str, Any],
    plan: str,
) -> tuple[dict[int, str], list[int]]:
    """Verify evidence against the original inventory and reconstructed plan."""
    logs = run.get("pytest")
    if not isinstance(logs, dict):
        raise ValueError("Missing hosted pytest evidence.")
    collected = logs.get("collection")
    receipts = logs.get("receipts")
    if (
        not isinstance(collected, dict)
        or not isinstance(receipts, list)
        or len(receipts) != parts
        or not all(isinstance(r, dict) for r in receipts)
        or fingerprint(collected) != binding["collection"]
        or fingerprint(receipts) != binding["receipts"]
        or collected.get("sha") != run["sha"]
        or (key == facts["run"]) != (not plan)
    ):
        raise ValueError("Wrong archived collection or receipts.")
    _check_collection(facts, collected)
    current = not plan and facts["basis"] == "paired"
    joined, ms = _replay_groups(run["sha"], receipts, collected, key, plan, current)
    if results(joined) != facts["outcomes"]:
        raise ValueError("Archived results differ from verified comparison.")
    if plan:
        if binding["plan"] != hashlib.sha256(plan.encode()).hexdigest():
            raise ValueError("Wrong archived partition.")
        return {}, ms
    sizes = collected["sizes"]
    if fingerprint({"sizes": sizes, "ms": ms}) != facts["timings"] or (
        not current and receipts[0]["outcome"] != facts["node_outcomes"]
    ):
        raise ValueError("Reference timing or serial identity differs from archive.")
    return _reference_plans(facts, sizes, joined, ms), ms


def _module_drift(
    layout: list[list[int]], baseline: list[int], observed: list[int]
) -> list[dict[str, int | float]]:
    """Compare identical modules in each actual group, without publishing IDs."""
    groups: list[dict[str, int | float]] = []
    for slot in layout:
        expected = sum(baseline[i] for i in slot)
        elapsed = sum(observed[i] for i in slot)
        changes = [observed[i] - baseline[i] for i in slot]
        groups.append(
            {
                "modules": len(slot),
                "reassigned_baseline_ms": expected,
                "observed_ms": elapsed,
                "slower": sum(value > 0 for value in changes),
                "faster": sum(value < 0 for value in changes),
                "largest_increase_ms": max(0, max(changes)),
                "largest_decrease_ms": max(0, -min(changes)),
                "median_ratio": median(observed[i] / baseline[i] for i in slot),
            }
        )
    return groups


def comparison_summary(data: dict[str, Any]) -> dict[str, object]:
    """Offline only. Supply successful log records and normalized Actions metadata."""
    if ("serial" in data) == ("baseline" in data):
        raise ValueError("Supply exactly one comparison baseline.")
    serial = json.dumps(data.get("baseline", data.get("serial")))
    facts, hashes = _reference_index(data["sha"], serial)
    trials = [json.dumps(row) for row in data["trials"]]
    chunks = [json.dumps(row) for row in data["timings"]]
    expected = verify_comparison(data["sha"], serial, trials)
    evidence = {str(row["run"]): row for row in data["trials"]}
    evidence[str(facts["run"])] = facts
    snapshot = timing_snapshot(serial, chunks)
    runs = data["runs"]
    if not isinstance(runs, dict) or set(runs) != set(expected):
        raise ValueError("Missing or unexpected Actions run.")
    metrics = {}
    plans: dict[int, str] = {}
    baseline_ms: list[int] = []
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
            or run.get("repository") != "Josh-Gamer/gamemarketlens"
            or run.get("workflow") != ".github/workflows/ci.yml"
            or (
                run["event"] != "workflow_dispatch"
                and not (
                    run["event"] == "push"
                    and facts.get("basis") == "paired"
                    and key == facts["run"]
                )
            )
            or run["runner"] != "ubuntu-24.04"
        ):
            raise ValueError("Wrong attempt, status, runner or candidate.")
        # verify_comparison always puts the baseline first. No trial may
        # supply the assignment against which its own receipts are checked.
        if key == facts["run"]:
            plans, baseline_ms = _verify_archived_run(
                key, run, evidence[key], parts, facts, ""
            )
            actual_ms = baseline_ms
            bits = (
                int(run["pytest"]["collection"]["default_bits"], 16) if parts > 1 else 0
            )
            rebuilt = {
                str(n): hashlib.sha256(text.encode()).hexdigest()
                for n, text in plans.items()
            }
            if hashes != rebuilt:
                raise ValueError("Reference plans differ from baseline timings.")
        else:
            plan = plans[parts]
            _, actual_ms = _verify_archived_run(
                key, run, evidence[key], parts, facts, plan
            )
            bits = int(str(read_plan(plan, data["sha"])["bits"]), 16)
        detail = _metrics(key, run, parts)
        layout = assign(run["pytest"]["collection"]["sizes"], bits, parts)
        detail["module_phases"] = _module_drift(layout, baseline_ms, actual_ms)
        if (
            key == facts["run"]
            and facts.get("basis") == "paired"
            and facts.get("scope") != "business:all:true"
        ):
            # A narrow push can seed pytest correctness, never full CI timing.
            continue
        metrics[str(parts)] = {"run": key, "attempt": attempt, **detail}
    return {"metrics": metrics, "snapshot": snapshot}


if __name__ == "__main__":
    # No Actions permissions, network, artifacts or automatic changes to scheduling.
    try:
        source = sys.stdin.buffer.read().decode("utf-8")
        result = comparison_summary(json.loads(source, object_pairs_hook=_unique))
        print(json.dumps(result, sort_keys=True))
    except (KeyError, TypeError, ValueError, AttributeError):
        raise SystemExit("Incomplete or mismatched CI comparison.") from None
