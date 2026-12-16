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
from tools.standing_inventory import Inventory, Target, Unobserved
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


def test_across_restarts_and_cycles_no_new_allowance(tmp_path: Path) -> None:
    h = provision(tmp_path)
    get = MagicMock(side_effect=payload)
    h = replace(h, fetch=get)
    for i in range(17):
        target = (
            T
            if i < 8
            else replace(T, scope=digest("later"), cycle=3, boot=digest("boot2"))
        )
        job = digest(["task", i])
        before = replace(h).sample(target, "name", job, "before")
        assert before.sequence == 2 * i + 1 and before.sampled == before.through == NOW
        with pytest.raises(Unobserved):
            h.sample(target, "name", job, "before")
        after = replace(h).sample(target, "name", job, "after")
        assert after.sequence == 2 * i + 2 and before.proof != after.proof
    with pytest.raises(Unobserved):
        h.sample(replace(T, cycle=3), "web", digest("more"), "before")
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
