"""No token or HTTP request is needed to verify the standing boot and refusal paths."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import Mock, call
from uuid import uuid4

import pytest
import uvicorn
from pydantic import SecretStr
from sqlalchemy import Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_lookup_execute, bff_lookup_keeper, render_entry
from game_market_intel.api.bff_joint_config import IGDB_KEYS, JointKeySource
from game_market_intel.api.bff_lookup_execute import Business
from game_market_intel.api.bff_lookup_host import Search
from game_market_intel.api.bff_provider_window import Controller
from game_market_intel.api.bff_standing_connection import standing_boot
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.acquisition_catalog import (
    CONTRACT as ACQUISITION,
)
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url
from game_market_intel.storage.postgresql.disposition_catalog import (
    CONTRACT as DISPOSITION,
)
from game_market_intel.storage.postgresql.intake_catalog import INTAKE_PROFILES
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT

if TYPE_CHECKING:
    from test_standing_name_adapter import Harness
else:
    from tests.unit.test_standing_name_adapter import Harness


@pytest.mark.parametrize(
    "drift",
    ["none", "trial", "build", "audience", "stamp", "origin", "contract", "url"],
)
@pytest.mark.parametrize(
    "contract,intake",
    [
        (CONTRACT, False),
        (DISPOSITION, False),
        (ACQUISITION, True),
        (INTAKE_PROFILES[-1], True),
    ],
)
def test_boot_rejects_wrong_target_before_either_source(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    drift: str,
    contract: str,
    intake: bool,
) -> None:
    original = Harness(monkeypatch).adapter
    trial, build, window = original.trial, original.build, original.window
    audience = digest(["serial-name-owner-v1", build, str(trial), str(original.owner)])
    expected = digest(
        [
            "standing-name-boot-v1",
            original.fence,
            window.permission,
            audience,
            build,
            str(trial),
        ]
    )
    install = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", install)
    keeper = Mock()
    monkeypatch.setattr(bff_lookup_keeper, "check_admission", keeper)
    prepare, serve = Mock(), Mock()
    monkeypatch.setattr(render_entry, "prepare_render_app", prepare)
    monkeypatch.setattr(uvicorn, "run", serve)
    raw = window.model_dump_json()
    with pytest.raises(ValueError):
        Controller.from_product_hold(raw)
    stamp = digest("other") if drift == "stamp" else expected
    if drift == "audience":
        audience = digest("wrong owner")
    if drift == "origin":
        raw = window.model_copy(
            update={"authorization": digest("different")}
        ).model_dump_json()
    mode = "standing-intake-v1" if intake else "standing-v1"
    monkeypatch.setenv("GMI_RENDER_IGDB_HOLD", f"{mode}:{audience}:{stamp}:{raw}")
    monkeypatch.setenv("PORT", "10000")
    render_entry.main()
    serve.assert_called_once()
    factories = prepare.call_args.kwargs["factories"]
    assert factories.discovery_controller is None
    controller = factories.standing_controller
    assert controller.active() and controller.boot_pin == stamp
    dsn = SecretStr("postgresql+psycopg://synthetic@127.0.0.1/lab")
    url = parse_postgresql_url(dsn)
    engine = Mock(
        spec=Engine,
        echo=False,
        hide_parameters=True,
        dialect=SimpleNamespace(driver="psycopg", name="postgresql"),
        url=url.set(database="other") if drift == "url" else url,
    )
    if drift == "trial":
        trial = uuid4()
    if drift == "build":
        build = "a" * 40
    keys = JointKeySource(
        {RELEASE: build, IGDB_KEYS[0]: "fake", IGDB_KEYS[1]: "synthetic"}
    )
    profiles = {"earlier"} if drift == "contract" else {contract}
    if drift == "none":
        if intake:
            with pytest.raises(Unconfirmed):
                standing_boot({DISPOSITION}, trial, keys, engine, dsn, controller)
            keeper.assert_not_called()
        gate = standing_boot(profiles, trial, keys, engine, dsn, controller)
        assert gate.covers(original.owner) and not gate.covers(uuid4())
        assert gate.controller.controller.contract == contract
        assert gate.intake is intake and gate.pending is None
        keeper.assert_called_once_with(dsn)
    else:
        with pytest.raises(Unconfirmed):
            standing_boot(profiles, trial, keys, engine, dsn, controller)
        keeper.assert_not_called()
    engine.connect.assert_not_called()
    logs = capsys.readouterr().out
    pins = [
        json.loads(line)["pin"]
        for line in logs.splitlines()
        if "standing_name_boot" in line
    ]
    assert pins == ([expected] if drift == "none" else [])
    assert ('"intake": true' in logs) == (intake and drift == "none")
    assert all(
        item not in logs
        for item in (str(trial), str(original.owner), audience, raw, "synthetic")
    )


@pytest.mark.parametrize("status", [429, 503, 200, None])
def test_failed_search_distinguishes_received_rejection_from_lost_reply(
    monkeypatch: pytest.MonkeyPatch,
    status: int | None,
) -> None:
    channel = Mock()
    channel.product = None
    channel.search = Search(mode="name", game_name="Synthetic Stone")
    channel.register.store.manifest.order.subject = None
    channel.record.return_value.at = None
    keeper = Mock()

    def send(phase: str, value: str, **kwargs: object) -> None:
        receive = kwargs["receive"]
        assert callable(receive)
        if phase == "validating":
            receive(IdentityHttpResponse(200, "application/json", None, b"{}"))
        else:
            assert phase == "querying"
            if status is None:
                raise TimeoutError()
            receive(IdentityHttpResponse(status, "application/json", "3", b"bad"))

    channel.send.side_effect = send
    monkeypatch.setattr(bff_lookup_execute, "validated", lambda *args: 30)
    item = Business(channel, "Synthetic Stone", lambda: True)
    with pytest.raises(TimeoutError if status is None else Unconfirmed):
        item._query(b"fake", keeper)
    assert channel.send.call_count == 2
    expected = [call("validated", 2, 30)]
    if status is not None:
        expected.append(call("cleanup", 3))
    assert channel.record.call_args_list == expected
    assert not item.candidates and not item.declined
