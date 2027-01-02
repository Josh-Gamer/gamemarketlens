"""Synthetic Render cuts only. No credentials or remote services."""

from __future__ import annotations

import json
import pickle
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.standing_inventory import (
    Evidence,
    Inventory,
    Lane,
    Startup,
    Target,
    Unobserved,
)
from tools.standing_render import Plan, Reader

NOW = datetime(2026, 1, 2, 3, tzinfo=UTC)
JOB = digest("synthetic")
KEY = "offline-only-invalid-example"
T = Target(
    digest("decision"),
    "srv-offline1234",
    2,
    digest("scope"),
    "dep-offline1234",
    "a" * 40,
    "test-1",
    NOW - timedelta(minutes=3),
    digest("boot"),
    NOW - timedelta(minutes=4),
    NOW + timedelta(minutes=40),
)


LAUNCH = Startup(T.start, NOW - timedelta(minutes=2), digest("independent boot"))
OBSERVED = replace(T, created=LAUNCH)


@pytest.mark.parametrize("exact", [False, True])
def test_submicrosecond_change_on_restart(tmp_path: Path, exact: bool) -> None:
    journal = provision(tmp_path)

    def stamp(fraction: str) -> bytes:
        row = instance()
        row["createdAt"] = "2026-01-02T02:57:00." + fraction + "Z"
        return json.dumps([row]).encode()

    first = "0000000" if exact else "0000001"
    get = MagicMock(
        side_effect=[
            payload("deploys"),
            stamp(first),
            payload("deploys"),
            stamp("0000009"),
        ]
    )
    job = T if exact else OBSERVED
    cut = replace(journal, fetch=get).sample(job, "name", JOB, "before")
    assert journal.recorded(job, "name", JOB, "before") == cut
    with pytest.raises(Unobserved):
        replace(journal, fetch=get).sample(job, "name", JOB, "after")
    assert get.call_count == 4


@pytest.mark.parametrize("case", ["start", "end", "ready", "short", "imprecise"])
def test_strict_api_timestamps(tmp_path: Path, case: str) -> None:
    data = deployment()
    deploy = data["deploy"]
    assert isinstance(deploy, dict)
    row = instance()
    if case == "start":
        deploy["startedAt"] = "2026-01-02T02:57:00.000000001Z"
    elif case == "end":
        deploy["finishedAt"] = "2026-01-02T03:00:00.000000001Z"
    elif case == "ready":
        row["createdAt"] = "2026-01-02T02:58:00.000000001Z"
    elif case == "short":
        row["createdAt"] = "2026-01-02T02:57Z"
    else:
        row["createdAt"] = "2026-01-02T02:57:00.0000000001Z"
    get = MagicMock(
        side_effect=[json.dumps([data]).encode(), json.dumps([row]).encode()]
    )
    with pytest.raises(Unobserved):
        replace(provision(tmp_path), fetch=get).sample(OBSERVED, "name", JOB, "before")


@pytest.mark.parametrize("milliseconds", [29_999, 30_000])
def test_startup_observation_deadline(tmp_path: Path, milliseconds: int) -> None:
    clock = NOW

    def fetch(path: str) -> bytes:
        nonlocal clock
        if path.endswith("/instances"):
            clock += timedelta(milliseconds=milliseconds)
        return payload(path)

    journal = replace(provision(tmp_path), now=lambda: clock, fetch=fetch)
    if milliseconds == 30_000:
        with pytest.raises(Unobserved):
            journal.sample(OBSERVED, "name", JOB, "before")
    else:
        assert journal.sample(OBSERVED, "name", JOB, "before").through == clock


def test_creation_time_bound_by_first_pair_across_restarts(tmp_path: Path) -> None:
    get = MagicMock(side_effect=payload)
    journal = replace(provision(tmp_path), fetch=get)
    first = journal.sample(OBSERVED, "name", JOB, "before")
    restarted = replace(journal)
    assert restarted.recorded(OBSERVED, "name", JOB, "before") == first
    assert get.call_count == 2
    assert restarted.sample(OBSERVED, "name", JOB, "after").sequence == 2
    next_job = digest("profile")
    for change in (
        T,
        replace(OBSERVED, instance="test-2"),
        replace(OBSERVED, boot=digest("foreign")),
        replace(OBSERVED, created=replace(LAUNCH, receipt=digest("different"))),
    ):
        with pytest.raises(Unobserved):
            restarted.sample(change, "profile", next_job, "before")
    assert get.call_count == 4
    assert restarted.sample(OBSERVED, "profile", next_job, "before").sequence == 3
    assert restarted.sample(OBSERVED, "profile", next_job, "after").sequence == 4
    later = replace(OBSERVED, scope=digest("new"), cycle=3, boot=digest("new boot"))
    assert restarted.sample(later, "name", JOB, "before").sequence == 5
    assert restarted.sample(later, "name", JOB, "after").sequence == 6
    assert get.call_count == 12 and journal.debits() == 6
    with pytest.raises(Unobserved):
        journal.sample(OBSERVED, "name", digest("late"), "before")
    assert get.call_count == 12


@pytest.mark.parametrize("point", ["before", "after", "next"])
def test_instance_change_within_bounds(tmp_path: Path, point: str) -> None:
    journal = provision(tmp_path)
    if point != "before":
        journal.sample(OBSERVED, "name", JOB, "before")
    if point == "next":
        journal.sample(OBSERVED, "name", JOB, "after")
    # Identical service and build, even a one microsecond change is significant.
    row = instance()
    if point == "before":
        row["id"] = "other-" + T.instance
    else:
        assert isinstance(T.created, datetime)
        row["createdAt"] = (T.created + timedelta(microseconds=1)).isoformat()
    get = MagicMock(side_effect=[payload("deploys"), json.dumps([row]).encode()])
    changed = replace(journal, fetch=get)
    with pytest.raises(Unobserved):
        if point == "next":
            changed.sample(OBSERVED, "profile", digest("more"), "before")
        else:
            changed.sample(
                OBSERVED, "name", JOB, "after" if point == "after" else "before"
            )
    assert get.call_count == 2
    with pytest.raises(Unobserved):
        journal.debits()
    with pytest.raises(Unobserved):
        changed.sample(OBSERVED, "name", JOB, "before")
    assert get.call_count == 2


@pytest.mark.parametrize(
    "change",
    ["valid", "label", "suffix", "case", "space", "type", "boot", "build", "service"],
)
def test_pinned_instance(tmp_path: Path, change: str) -> None:
    full = "runtime-East_" + T.instance
    pin = digest(
        [
            "standing-instance-id-v1",
            "srv-elsewhere12" if change == "service" else T.service,
            "0" * 40 if change == "build" else T.build,
            JOB if change == "boot" else T.boot,
            full,
        ]
    )
    target = replace(OBSERVED, created=replace(LAUNCH, instance_pin=pin))
    assert target.witness() != OBSERVED.witness()
    row = instance()
    row["id"] = {
        "label": T.instance,
        "suffix": "replica-" + full,
        "case": full.lower(),
        "space": full + " ",
        "type": 123,
    }.get(change, full)
    get = MagicMock(side_effect=[payload("deploys"), json.dumps([row]).encode()])
    journal = replace(provision(tmp_path), fetch=get)
    if change == "valid":
        cut = journal.sample(target, "name", JOB, "before")
        assert journal.recorded(target, "name", JOB, "before") == cut
        with pytest.raises(Unobserved):
            journal.recorded(OBSERVED, "name", JOB, "before")
    else:
        with pytest.raises(Unobserved) as stopped:
            journal.sample(target, "name", JOB, "before")
        failure = stopped.value.observation
        assert failure is not None and failure.reason == "id_mismatch"
        with pytest.raises(Unobserved):
            journal.debits()
    assert get.call_count == 2


@pytest.mark.parametrize(
    "opening",
    [
        replace(LAUNCH, instance_pin="0" * 64),
        replace(LAUNCH, instance_pin=LAUNCH.receipt),
        replace(LAUNCH, receipt=T.boot),
        replace(LAUNCH, ready=NOW + timedelta(seconds=1)),
        replace(LAUNCH, earliest=NOW),
        replace(LAUNCH, earliest=NOW - timedelta(hours=4)),
        replace(LAUNCH, receipt="0" * 64),
    ],
)
def test_invalid_launch_denied_before_get(tmp_path: Path, opening: Startup) -> None:
    get = MagicMock(side_effect=payload)
    journal = replace(provision(tmp_path), fetch=get)
    with pytest.raises(Unobserved):
        journal.sample(replace(T, created=opening), "name", JOB, "before")
    assert journal.debits() == 0
    get.assert_not_called()


@pytest.mark.parametrize("source", ["api", "dashboard", "overlap", "missing"])
def test_both_creation_bounds_and_one_live_instance(
    tmp_path: Path, source: str
) -> None:
    data = deployment()
    job = OBSERVED
    one = instance()
    rows = [one]
    if source == "api":
        deploy = data["deploy"]
        assert isinstance(deploy, dict)
        deploy["startedAt"] = LAUNCH.ready.isoformat()
    elif source == "dashboard":
        job = replace(OBSERVED, created=replace(LAUNCH, ready=T.start))
    elif source == "overlap":
        rows.append(one)
    else:
        del one["ready"]
    get = MagicMock(
        side_effect=[json.dumps([data]).encode(), json.dumps(rows).encode()]
    )
    journal = replace(provision(tmp_path), fetch=get)
    with pytest.raises(Unobserved) as refused:
        journal.sample(job, "name", JOB, "before")
    failure = refused.value.observation
    assert failure == (
        "instance",
        "verify",
        {
            "api": "deploy_early",
            "dashboard": "startup_late",
            "overlap": "multiple",
            "missing": "ready_missing",
        }[source],
    )
    assert get.call_count == 2


def deployment() -> dict[str, object]:
    return {
        "deploy": {
            "id": T.deployment,
            "status": "live",
            "commit": {"id": T.build, "message": "OMITTED"},
            "startedAt": T.start.isoformat(),
            "finishedAt": (NOW - timedelta(minutes=1)).isoformat(),
        },
        "cursor": "next-page",
    }


def instance() -> dict[str, object]:
    assert isinstance(T.created, datetime)
    return {
        "id": T.instance,
        "createdAt": T.created.isoformat(),
        "status": "RUNNING",
        "ready": True,
    }


def payload(path: str) -> bytes:
    return json.dumps(
        [instance() if path.endswith("/instances") else deployment()]
    ).encode()


def provision(root: Path) -> Inventory:
    (root / "authority").write_bytes(Inventory.identity(T.decision, T.service).encode())
    return Inventory(root, T.decision, T.service, lambda *_: True, lambda: NOW, payload)


type _VerifiedPair = tuple[Lane, str, Evidence, Evidence]


def test_preflight_requires_the_right_round_for_empty_history(tmp_path: Path) -> None:
    get = MagicMock()
    journal = replace(provision(tmp_path), fetch=get)
    third = replace(T, cycle=3, scope=digest("later"), boot=digest("new"), start=NOW)
    assert journal.preflight(T, NOW, previous=None, verified=(), planned=17) == 68
    assert journal.preflight(third, NOW, previous=T, verified=(), planned=1) == 68
    for previous in (
        None,
        third,
        replace(T, decision=digest("foreign")),
        replace(T, service="srv-other12345"),
        replace(T, scope=third.scope),
        replace(T, boot=third.boot),
        replace(T, start=NOW),
    ):
        with pytest.raises(Unobserved):
            journal.preflight(third, NOW, previous=previous, verified=(), planned=1)
    for count in (0, 18, True):
        with pytest.raises(Unobserved):
            journal.preflight(T, NOW, previous=None, verified=(), planned=count)
    for target in (replace(T, decision=digest("other")), replace(T, until=NOW)):
        with pytest.raises(Unobserved):
            journal.preflight(target, NOW, previous=None, verified=(), planned=1)
    get.assert_not_called()


@pytest.mark.parametrize("prior", [T, OBSERVED])
def test_preflight_checks_each_previous_sample_and_budget(
    tmp_path: Path, prior: Target
) -> None:
    journal = provision(tmp_path)
    get = MagicMock()
    offline = replace(journal, fetch=get, current=MagicMock(return_value=False))
    later = replace(
        prior, cycle=3, scope=digest("new scope"), boot=digest("new boot"), start=NOW
    )

    def pair(lane: Lane, job: str) -> _VerifiedPair:
        return (
            lane,
            job,
            journal.sample(prior, lane, job, "before"),
            journal.sample(prior, lane, job, "after"),
        )

    first = pair("name", JOB)
    last = pair("profile", digest("second"))

    def check(
        rows: tuple[_VerifiedPair, ...],
        previous: Target = prior,
        target: Target = later,
        count: int = 15,
    ) -> int:
        return offline.preflight(
            target, NOW, previous=previous, verified=rows, planned=count
        )

    complete = (first, last)
    assert check(complete) == 60
    assert check(complete, count=1) == 60
    with pytest.raises(Unobserved):
        check(complete, count=16)
    bad: tuple[tuple[_VerifiedPair, ...], ...] = (
        (first,),
        (first, last, last),
        (last, first),
        (first, first),
        (("identity", JOB, first[2], first[3]), last),
        (("name", digest("wrong"), first[2], first[3]), last),
        (("name", JOB, first[3], first[2]), last),
        (("name", JOB, replace(first[2], proof=digest("wrong")), first[3]), last),
    )
    for mismatch in bad:
        with pytest.raises(Unobserved):
            check(mismatch)
    with pytest.raises(Unobserved):
        check(complete, previous=replace(prior, instance="foreign"))
    with pytest.raises(Unobserved):
        check(complete, target=replace(later, start=NOW - timedelta(seconds=1)))
    with pytest.raises(Unobserved):
        different = LAUNCH if prior == T else T.created
        check(complete, target=replace(later, created=different))
    if prior == OBSERVED:
        changed = replace(LAUNCH, receipt=digest("different startup"))
        with pytest.raises(Unobserved):
            check(complete, previous=replace(prior, created=changed))
    get.assert_not_called()


def test_preflight_never_reuses_unpaired_torn_or_untimed_rows(tmp_path: Path) -> None:
    journal = provision(tmp_path)
    get = MagicMock()
    offline = replace(journal, fetch=get)
    third = replace(T, cycle=3, scope=digest("later"), boot=digest("new"), start=NOW)
    before = journal.sample(T, "name", JOB, "before")
    with pytest.raises(Unobserved):
        offline.preflight(third, NOW, previous=T, verified=(), planned=1)
    assert journal.debits() == 1
    after = journal.sample(T, "name", JOB, "after")
    rows: tuple[_VerifiedPair, ...] = (("name", JOB, before, after),)
    root = journal.identity(T.decision, T.service)
    for item in (before, after):
        n = item.sequence
        event = (tmp_path / f"{n}.start").read_text("ascii")
        tail = digest([root, n, event, item.proof])
        (tmp_path / f"{n}.done").write_text(item.proof + ":" + tail, encoding="ascii")
    assert journal.debits() == 2
    with pytest.raises(Unobserved):
        offline.preflight(third, NOW, previous=T, verified=rows, planned=1)
    (tmp_path / "2.done").write_bytes(b"torn")
    with pytest.raises(Unobserved):
        offline.preflight(third, NOW, previous=T, verified=rows, planned=1)
    get.assert_not_called()


@pytest.mark.parametrize("base", [T, OBSERVED])
def test_across_restarts_and_cycles_no_new_allowance(
    tmp_path: Path, base: Target
) -> None:
    h = provision(tmp_path)
    get = MagicMock(side_effect=payload)
    h = replace(h, fetch=get)
    for i in range(17):
        target = (
            base
            if i < 8
            else replace(base, scope=digest("later"), cycle=3, boot=digest("boot2"))
        )
        job = digest(["task", i])
        before = replace(h).sample(target, "name", job, "before")
        assert before.sequence == 2 * i + 1 and before.sampled == before.through == NOW
        with pytest.raises(Unobserved):
            h.sample(target, "name", job, "before")
        after = replace(h).sample(target, "name", job, "after")
        assert after.sequence == 2 * i + 2 and before.proof != after.proof
    with pytest.raises(Unobserved):
        h.sample(target, "web", digest("more"), "before")
    assert get.call_count == 68
    assert get.call_args_list[0].args == (
        "/v1/services/srv-offline1234/deploys?"
        "status=created&status=queued&status=build_in_progress&"
        "status=pre_deploy_in_progress&status=update_in_progress&status=live&limit=2",
    )
    assert get.call_args_list[1].args == ("/v1/services/srv-offline1234/instances",)
    for path in tmp_path.iterdir():
        raw = path.read_text("ascii")
        assert not any(
            f in raw for f in (KEY, "OMITTED", T.service, T.instance, T.build)
        )


@pytest.mark.parametrize(
    "case",
    [
        "overlap",
        "queued",
        "wrong-build",
        "wrong-install",
        "future",
        "multiple",
        "other",
        "restart",
        "unready",
        "pending",
        "omitted",
        "too-large",
        "malformed",
        "duplicate",
        "error",
    ],
)
def test_no_bad_cut_or_retry(tmp_path: Path, case: str) -> None:
    d = deployment()
    row = instance()
    fields = d["deploy"]
    assert isinstance(fields, dict)
    calls: list[str] = []

    def get(path: str) -> bytes:
        calls.append(path)
        if path.endswith("/instances"):
            if case == "multiple":
                return json.dumps([row, row]).encode()
            if case == "other":
                row.update(id="another")
            if case == "restart":
                row.update(createdAt=NOW.isoformat())
            if case == "unready":
                row.update(ready=1)
            if case == "pending":
                row.update(status="PENDING")
            if case == "omitted":
                del row["ready"]
            return json.dumps([row]).encode()
        if case == "overlap":
            return json.dumps([d, d]).encode()
        if case == "queued":
            fields.update(status="queued")
        if case == "wrong-build":
            fields.update(commit={"id": "b" * 40})
        if case == "wrong-install":
            fields.update(id="wrong")
        if case == "future":
            fields.update(finishedAt=(NOW + timedelta(seconds=1)).isoformat())
        if case == "too-large":
            return b" " * 131073
        if case == "malformed":
            return KEY.encode()
        if case == "duplicate":
            return b'[{"deploy":{},"deploy":{}}]'
        if case == "error":
            raise TimeoutError(KEY)
        return json.dumps([d]).encode()

    h = replace(provision(tmp_path), fetch=get)
    with pytest.raises(Unobserved) as error:
        h.sample(T, "identity", JOB, "before")
    assert not error.value.args and error.value.__context__ is None
    n = len(calls)
    assert n in (1, 2)
    with pytest.raises(Unobserved):
        replace(h).sample(T, "identity", digest("second"), "before")
    assert len(calls) == n and not (tmp_path / "1.done").exists()


def test_pair_binding_and_corruption(tmp_path: Path) -> None:
    h = provision(tmp_path)
    h.sample(T, "prepared", JOB, "before")
    denied = replace(h, fetch=MagicMock())
    for other in (
        replace(T, service="srv-otherservice"),
        replace(T, cycle=1),
        replace(T, boot=digest("different")),
        replace(T, until=NOW),
        replace(T, until=NOW + timedelta(hours=3)),
    ):
        with pytest.raises(Unobserved):
            denied.sample(other, "prepared", JOB, "after")
    with pytest.raises(Unobserved):
        denied.sample(T, "web", JOB, "after")
    with pytest.raises(Unobserved):
        denied.sample(T, "prepared", digest("task 2"), "after")
    (tmp_path / "1.done").write_bytes(b"a" * 64 + b":" + b"b" * 64)
    with pytest.raises(Unobserved):
        denied.sample(T, "prepared", JOB, "after")
    assert isinstance(denied.fetch, MagicMock)
    denied.fetch.assert_not_called()


def test_stop_during_observation(tmp_path: Path) -> None:
    allow = MagicMock(side_effect=[True, True, False])
    h = replace(
        provision(tmp_path), current=allow, fetch=MagicMock(side_effect=payload)
    )
    with pytest.raises(Unobserved):
        h.sample(T, "pdf", JOB, "before")
    assert isinstance(h.fetch, MagicMock) and h.fetch.call_count == 1


@pytest.mark.parametrize("shift", [-1, 30, 31])
def test_stop_before_second_get_for_expired_cut(tmp_path: Path, shift: int) -> None:
    get = MagicMock(side_effect=payload)
    clock = MagicMock(side_effect=[NOW, NOW, NOW, NOW + timedelta(seconds=shift)])
    h = replace(provision(tmp_path), now=clock, fetch=get)
    with pytest.raises(Unobserved):
        h.sample(T, "name", JOB, "before")
    assert get.call_count == 1 and not (tmp_path / "1.done").exists()


def test_concurrent_observer_claim(tmp_path: Path) -> None:
    get = MagicMock(side_effect=payload)
    h = replace(provision(tmp_path), fetch=get)

    def sample(_: int) -> int:
        try:
            return replace(h).sample(T, "name", JOB, "before").sequence
        except Unobserved:
            return 0

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert sum(pool.map(sample, range(8))) == 1
    assert get.call_count == 2


@pytest.mark.parametrize(
    "case",
    [
        "ok",
        "wrong-permission",
        "invalid",
        "toolong",
        "closed",
        "redirect",
        "bad-type",
        "cached",
        "revoke",
        "error",
        "short",
    ],
)
def test_reader_requires_reviewed_scope_and_stops_on_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    provision(tmp_path)
    active = True
    p = Plan(T, tmp_path, digest("read-only"), lambda *_: active)
    link = MagicMock()
    client = MagicMock(return_value=link)
    monkeypatch.setattr("tools.standing_render.HTTPSConnection", client)

    def connected() -> None:
        nonlocal active
        if case == "revoke":
            active = False

    link.connect.side_effect = connected

    def receive() -> MagicMock:
        response = MagicMock()
        r = response.__enter__.return_value
        r.status = 302 if case == "redirect" else 200
        body = payload(link.request.call_args.args[1])
        r.read.return_value = body
        headers = {
            "Content-Type": "text/html" if case == "bad-type" else "application/json",
            "Age": "1" if case == "cached" else "0",
            "Content-Length": str(
                140000 if case == "toolong" else len(body) + int(case == "short")
            ),
        }
        r.getheader.side_effect = headers.get
        if case == "error":
            raise OSError(KEY)
        return response

    link.getresponse.side_effect = receive
    if case in ("wrong-permission", "invalid"):
        with pytest.raises(Unobserved):
            Reader(
                p,
                KEY if case != "invalid" else KEY + "\r",
                lambda _: case != "wrong-permission",
                lambda: NOW,
            )
        client.assert_not_called()
        return
    reader = Reader(p, KEY, lambda _: True, lambda: NOW)
    with pytest.raises(TypeError):
        pickle.dumps(reader)
    assert KEY not in repr(reader)
    if case == "closed":
        reader.close()
    if case == "ok":
        assert reader.sample("name", JOB, "before").sequence == 1
        assert client.call_count == 2 and link.request.call_count == 2
        assert client.call_args.args == ("api.render.com",)
        assert client.call_args.kwargs["context"].check_hostname
        assert link.request.call_args.args[0] == "GET"
        reader.close()
    else:
        with pytest.raises(Unobserved) as error:
            reader.sample("name", JOB, "before")
        assert not error.value.args and error.value.__context__ is None
        assert client.call_count == int(case != "closed")
        assert link.request.call_count == int(case not in ("closed", "revoke"))
    assert link.close.call_count == client.call_count
    n = client.call_count
    with pytest.raises(Unobserved):
        reader.sample("name", JOB, "after")
    assert client.call_count == n
