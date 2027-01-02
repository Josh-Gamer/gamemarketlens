"""Exercise real Render control parsing, service boot and receipt binding offline."""

from __future__ import annotations

import json
from threading import Lock
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
import uvicorn
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import Engine
from test_render_entry import render_inputs
from test_standing_choice_client import Pair

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api import bff_lookup_keeper, render_entry
from game_market_intel.api.bff_choice_endpoint import ChoiceEndpoint
from game_market_intel.api.bff_joint_config import IGDB_KEYS, JointKeySource
from game_market_intel.api.bff_standing_connection import standing_boot
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.configuration import parse_postgresql_url
from game_market_intel.storage.postgresql.intake_catalog import INTAKE_PROFILES
from tools import standing_choice_client as local

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "contract",
    [
        "gml-security-v184-standing-tenth",
        "gml-security-v185-standing-eleventh",
        "gml-security-v186-standing-twelfth",
        "gml-security-v187-standing-successions",
        "gml-security-v188-standing-expired",
        "gml-security-v189-standing-replacement",
    ],
)
@pytest.mark.parametrize("tenth", [False, True])
def test_installed_binding(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    contract: str,
    tenth: bool,
) -> None:
    from game_market_intel.research_reports.model_recovery import (
        canonical_sha256 as digest,
    )

    monkeypatch.setattr(local, "_PROCESS_SLOT", Lock())
    pair = Pair(tmp_path)
    try:
        client = pair.start(pair.exchange)
        b = pair.config.binding
        origin = pair.config.origin
        public = client.public_bytes_raw().hex()
        plan = wire.commitment(b)
        expected = wire.boot_receipt(origin, public, plan, b.boot)
        audience = owner_pin(b.build, b.trial, b.owner)
        mode = "standing-choice-z10-v1" if tenth else "standing-choice-v1"
        pins = (digest("first"), digest("third"), digest("login")) if tenth else ()
        config = ":".join(
            (
                mode,
                audience,
                b.boot,
                public,
                plan,
                *pins,
                b.window.model_dump_json(),
            )
        )
        inputs = render_inputs(tmp_path, custom=True)
        inputs.update(
            GMI_RENDER_IGDB_HOLD=config,
            GMI_BFF_EXPECTED_ORIGIN=origin,
            GMI_BFF_CALLBACK_URI=origin + "/api/v1/auth/callback",
        )
        for key, value in inputs.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setenv("PORT", "10000")
        build = Mock(return_value=FastAPI())
        serve = Mock()
        monkeypatch.setattr(render_entry, "create_protected_web_app", build)
        monkeypatch.setattr(uvicorn, "run", serve)
        monkeypatch.setattr(
            igdb_maintenance, "issuance", igdb_maintenance.IssuanceHold()
        )
        monkeypatch.setattr(bff_lookup_keeper, "check_admission", Mock())
        render_entry.main()
        app = serve.call_args.args[0]
        assert [m.cls for m in app.user_middleware[:2]] == [
            render_entry.RenderFreeIngress,
            ChoiceEndpoint,
        ]
        web, handoff = (m.kwargs["ready"] for m in app.user_middleware[:2])
        app.state.gmi_web_ready = False
        assert handoff() is False
        app.state.gmi_web_ready = True
        app.state.gmi_product_worker_running = Mock(return_value=False)
        assert web() is True and handoff() is False
        app.state.gmi_product_worker_running.return_value = True
        assert handoff() is True
        app.state.gmi_product_worker_running.return_value = False
        assert handoff() is False and web() is True

        controller = build.call_args.kwargs["factories"].standing_controller
        assert controller.intake and controller.active()
        with pytest.raises(Unconfirmed):
            controller.receiver.receipt()
        dsn = SecretStr("postgresql+psycopg://synthetic@127.0.0.1/lab")
        engine = Mock(
            spec=Engine,
            echo=False,
            hide_parameters=True,
            dialect=SimpleNamespace(driver="psycopg", name="postgresql"),
            url=parse_postgresql_url(dsn),
        )
        keys = JointKeySource(
            {RELEASE: b.build, IGDB_KEYS[0]: "fake", IGDB_KEYS[1]: "synthetic"}
        )
        assert contract in INTAKE_PROFILES
        args = ({contract}, b.trial, keys, engine, dsn, controller)
        if tenth:
            with pytest.raises(Unconfirmed):
                standing_boot({"gml-security-v183-position-zero"}, *args[1:])
        pinned = tenth and contract == "gml-security-v189-standing-replacement"
        service = f"srv-{plan[:16]}"
        full = "example-Full_123"
        if pinned:
            with pytest.raises(Unconfirmed):
                standing_boot(*args)
            keys = JointKeySource(
                dict(keys.source, RENDER_SERVICE_ID=service, RENDER_INSTANCE_ID=full)
            )
            args = ({contract}, b.trial, keys, engine, dsn, controller)
        gate = standing_boot(*args)
        assert gate.covers(b.owner) and gate.controller.choice_relay is not None
        from game_market_intel.api.bff_standing_handoff import ServiceRound

        binding = gate.controller.choice_relay._binding
        assert isinstance(binding, ServiceRound) and binding.contract == contract
        assert controller.receiver.receipt() == expected
        with pytest.raises(Unconfirmed):
            standing_boot(*args)
        engine.connect.assert_not_called()
        logs = capsys.readouterr().out
        rows = [
            json.loads(line)
            for line in logs.splitlines()
            if "standing_name_boot" in line
        ]
        record: dict[str, object] = {
            "event": "standing_name_boot",
            "pin": b.boot,
            "intake": True,
            "choice_receiver": expected,
        }
        if tenth:
            record["wait_receiver"] = digest([mode, expected, *pins])
            assert all(pin not in logs for pin in pins)
        if pinned:
            record["instance_pin"] = digest(
                ["standing-instance-id-v1", service, b.build, b.boot, full]
            )
        assert service not in logs and full not in logs
        assert rows == [record]
        assert public not in logs and plan not in logs and config not in logs
        for index in range(4):
            values = [origin, public, plan, b.boot]
            values[index] = "https://other.invalid" if index == 0 else "a" * 64
            assert wire.boot_receipt(*values) != expected
        controller.receiver.close()
        assert gate.controller.choice_relay.closed
    finally:
        pair.stopped.set_result(None)
        pair.batch.rig.clean()
