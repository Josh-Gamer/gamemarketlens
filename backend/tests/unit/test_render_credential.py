"""Synthetic fifth slot, local revision, observer authority and no transport."""

import json
import runpy
import sys
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from tools import project_credentials as vault
from tools import render_credential as render
from tools import render_window
from tools import standing_session as control
from tools.database_diagnostics import Denied
from tools.standing_inventory import Unobserved

if TYPE_CHECKING:
    from test_project_credentials import Local
    from test_standing_control import Rig
    from test_standing_session import scheduler
else:
    from tests.unit.test_project_credentials import Local
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_session import scheduler

SECRET = "rnd_" + "SyntheticOnly" * 3
SCOPE = render.Scope("tea-synthetic0001", "srv-synthetic0001", render.PURPOSE)


@pytest.mark.parametrize("arguments", [[], ["--render"], ["--all", "a", "b"]])
def test_no_management_without_isolated_mode(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    path = Path(render_window.__file__).with_name("credential_window.py")
    monkeypatch.setattr(sys, "argv", [str(path), *arguments, "no-mapping", "no-digest"])
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(sys, "flags", Mock(wraps=sys.flags, isolated=0))
    monkeypatch.setattr(
        "os._exit", Mock(side_effect=AssertionError("Unexpected startup"))
    )
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(path), run_name="__main__")
    assert stop.value.code == 2


@pytest.fixture()
def store(monkeypatch: pytest.MonkeyPatch) -> Local:
    backend = Local()
    monkeypatch.setattr(vault, "_Windows", lambda: backend)
    return backend


def test_local_scope_and_explicit_replacement(store: Local, tmp_path: Path) -> None:
    path = tmp_path / "mapping.json"
    raw = json.dumps(
        dict(workspace=SCOPE.workspace, service=SCOPE.service, purpose=SCOPE.purpose)
    ).encode()
    path.write_bytes(raw)
    pin = sha256(raw).hexdigest()
    assert render_window.mapping(path, pin) == SCOPE
    path.write_bytes(raw + b" ")
    with pytest.raises(Denied):
        render_window.mapping(path, pin)
    assert len(vault.SLOTS) == 4
    assert render.status(SCOPE) == "未保存"
    for permissions in (
        (),
        ("deploys:read",),
        (*render.READ, "env:read"),
        (*render.READ, "deploys:write"),
    ):
        with pytest.raises(Denied):
            render.save(SCOPE, SECRET, confirmed=permissions)
    with pytest.raises(Denied):
        render.save(SCOPE, "sk-proj-" + "x" * 40, confirmed=render.READ)
    assert not store.data
    entry = render.save(SCOPE, SECRET, confirmed=render.READ)
    assert set(store.data) == {SCOPE.name()}
    assert SECRET not in repr(entry) + entry.pin() + render.status(SCOPE)
    with pytest.raises(Denied):
        render.save(SCOPE, SECRET, confirmed=render.READ)
    for bad in (
        replace(SCOPE, workspace="tea-another000001"),
        replace(SCOPE, service="srv-another000001"),
    ):
        with pytest.raises(vault.Missing):
            render.current(bad)
        store.data[bad.name()] = store.data[SCOPE.name()]
        with pytest.raises(vault.Invalid):
            render.current(bad)
        del store.data[bad.name()]
    with pytest.raises(Denied):
        render.current(replace(SCOPE, purpose="deploy"))
    with render._open(SCOPE) as (seen, buf):
        assert entry == seen and buf.decode() == SECRET
    assert not any(buf)
    new = render.save(SCOPE, SECRET + "V2", confirmed=render.READ, replace=True)
    assert render.current(SCOPE) == new and entry.pin() != new.pin()
    render.clear(SCOPE)
    assert not store.data and render.status(SCOPE) == "未保存"


@pytest.mark.parametrize(
    "problem",
    ["changed", "cleared", "expired", "revoked", "extra", "wrong", "missing", "valid"],
)
def test_observer_binds_permission_and_exact_slot(
    store: Local, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    s = scheduler(r)
    scope = replace(SCOPE, service=r.target.service)
    entry = render.save(scope, SECRET, confirmed=render.READ)
    review = replace(s.review, saved=entry)
    if problem == "extra":
        review = replace(review, permissions=(*render.READ, "env:read"))
    if problem == "wrong":
        review = replace(
            review,
            saved=replace(entry, scope=replace(scope, service="srv-elsewhere0001")),
        )
    if problem == "expired":
        review = replace(review, until=r.clock)
    if problem == "revoked":
        r.active = False
    plan = replace(s.plan, permissions=review.pin())
    if problem == "missing":
        render.clear(scope)
    store.reads.clear()
    if problem in {"revoked", "expired", "wrong", "extra", "missing"}:
        with pytest.raises(Unobserved) as err:
            control.stored_binding(plan, review, s.trusted, lambda: r.clock)
        assert not r.reads and not err.value.args and not err.value.__context__
        if problem != "missing":
            assert not store.reads
        return
    binding = control.stored_binding(plan, review, s.trusted, lambda: r.clock)
    assert binding == sha256((review.pin() + SECRET).encode()).digest()
    s = replace(s, plan=plan, review=review, key_binding=binding)
    session = control.Session(s, lambda: r.clock, lambda: True)
    with pytest.raises(Unobserved):
        session.load(SECRET)
    session = control.Session(s, lambda: r.clock, lambda: True)
    session.load_saved()
    assert session.ready() and session._present(plan)
    assert not r.reads and SECRET not in repr(s)
    if problem == "changed":
        render.save(scope, SECRET + "2", confirmed=render.READ, replace=True)
    elif problem == "cleared":
        render.clear(scope)
    session.close()
    later = control.Session(s, lambda: r.clock, lambda: True)
    if problem == "valid":
        later.load_saved()
        assert later.ready()
        render.clear(scope)
        assert not later._present(plan)
        later.close()
    else:
        with pytest.raises(Unobserved):
            later.load_saved()
        assert later.stopped
    assert not r.reads


def test_no_fallback_or_diagnostic_leak(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vault, "_Windows", Mock(side_effect=vault.Unavailable))
    with pytest.raises(vault.Unavailable) as err:
        render.save(SCOPE, SECRET, confirmed=render.READ)
    assert "不可用" in render.status(SCOPE)
    assert SECRET not in str(err.value)
