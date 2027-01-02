"""Exercise real Render control parsing, service boot and receipt binding offline."""

from __future__ import annotations

import json
from threading import Lock
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest
import uvicorn
from sqlalchemy import Engine
from test_render_entry import render_inputs
from test_standing_choice_client import Pair

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api import bff_lookup_keeper, protected_app, render_entry
from game_market_intel.api.bff_choice_endpoint import ChoiceEndpoint
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_standing_connection import standing_boot
from game_market_intel.api.bff_standing_instance import INSTANCE_ID, SERVICE_ID
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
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
        service = f"srv-{plan[:16]}"
        full = "example-Full_123"
        inputs = render_inputs(tmp_path, custom=True)
        inputs.update(
            GMI_RENDER_IGDB_HOLD=config,
            GMI_BFF_EXPECTED_ORIGIN=origin,
            GMI_BFF_CALLBACK_URI=origin + "/api/v1/auth/callback",
            GMI_BFF_REPORT_MODEL=LUNA_MODEL,
            GMI_BFF_RESEARCH_MODE="joint_trial",
            GMI_BFF_RESEARCH_TRIAL=json.dumps(
                {
                    "version": "private-research-v2",
                    "trial_id": str(b.trial),
                    "owner_user_id": str(b.owner),
                }
            ),
            GMI_BFF_PRODUCT_QUEUE_ENABLED="true",
            RENDER_GIT_COMMIT=b.build,
            RENDER_SERVICE_ID=service,
            RENDER_INSTANCE_ID=full,
        )
        for key, value in inputs.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setenv("PORT", "10000")
        from game_market_intel.api.bff_application_resources import (
            BffApplicationResources,
        )

        build = Mock(wraps=BffApplicationResources)
        serve = Mock()
        if tenth:
            with monkeypatch.context() as isolated:
                isolated.setenv("GMI_RENDER_IGDB_HOLD", mode + ":invalid")
                with pytest.raises(SystemExit) as stopped:
                    render_entry.main()
                assert stopped.value.code == 2
                assert json.loads(capsys.readouterr().out) == {
                    "event": "standing_start_rejected",
                    "stage": "render_configuration",
                    "reason": "invalid_inputs",
                }
        monkeypatch.setattr(protected_app, "BffApplicationResources", build)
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

        settings, factories = build.call_args.args
        controller = factories.standing_controller
        keys = settings.joint_key_source
        assert isinstance(keys, JointKeySource)
        assert (SERVICE_ID in keys.source) is tenth
        assert (INSTANCE_ID in keys.source) is tenth
        monkeypatch.setenv(INSTANCE_ID, "changed-after-snapshot")
        monkeypatch.delenv(SERVICE_ID)
        assert controller.intake and controller.active()
        with pytest.raises(Unconfirmed):
            controller.receiver.receipt()
        dsn = settings.databases.authenticated
        engine = Mock(
            spec=Engine,
            echo=False,
            hide_parameters=True,
            dialect=SimpleNamespace(driver="psycopg", name="postgresql"),
            url=parse_postgresql_url(dsn),
        )
        assert contract in INTAKE_PROFILES
        args = ({contract}, b.trial, keys, engine, dsn, controller)
        if tenth:
            with pytest.raises(Unconfirmed):
                standing_boot({"gml-security-v183-position-zero"}, *args[1:])
        pinned = tenth and contract == "gml-security-v189-standing-replacement"
        if pinned:
            assert keys.source[INSTANCE_ID] == full
            assert keys.source[SERVICE_ID] == service
            capsys.readouterr()
            for field, invalid, reason in (
                (SERVICE_ID, None, "service_missing"),
                (SERVICE_ID, "invalid service", "service_format"),
                (INSTANCE_ID, None, "instance_missing"),
                (INSTANCE_ID, "invalid instance", "instance_format"),
            ):
                altered = inputs.copy()
                if invalid is None:
                    del altered[field]
                else:
                    altered[field] = invalid
                render_entry.prepare_render_app(altered, factories=factories)
                bad = build.call_args.args[0].joint_key_source
                with pytest.raises(Unconfirmed):
                    standing_boot({contract}, b.trial, bad, engine, dsn, controller)
                assert json.loads(capsys.readouterr().out) == {
                    "event": "standing_start_rejected",
                    "stage": "instance_pin",
                    "reason": reason,
                }
            with monkeypatch.context() as isolated:
                isolated.setattr(
                    bff_lookup_keeper,
                    "check_admission",
                    Mock(side_effect=RuntimeError(full)),
                )
                with pytest.raises(RuntimeError):
                    standing_boot(*args)
                assert json.loads(capsys.readouterr().out) == {
                    "event": "standing_start_rejected",
                    "stage": "database_admission",
                    "reason": "rejected",
                }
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
        assert json.loads(logs.splitlines()[-1]) == {
            "event": "standing_start_rejected",
            "stage": "receiver_binding",
            "reason": "rejected",
        }
        if pinned:
            from dataclasses import replace

            from test_standing_inventory import LAUNCH, OBSERVED, instance

            from tools import standing_inventory as inventory

            target = replace(
                OBSERVED,
                service=service,
                build=b.build,
                boot=b.boot,
                created=replace(LAUNCH, instance_pin=rows[0]["instance_pin"]),
            )
            start = (LAUNCH.earliest, 0)
            end = (LAUNCH.ready, 0)
            row = instance()
            row["id"] = full
            assert inventory._ready(json.dumps([row]).encode(), target, start, end)
            row["id"] = full.lower()
            with pytest.raises(inventory.Unobserved) as mismatch:
                inventory._ready(json.dumps([row]).encode(), target, start, end)
            failure = mismatch.value.observation
            assert failure is not None and failure.reason == "id_mismatch"
            for stage in ("choice_receipt", "wait_receipt"):
                with monkeypatch.context() as isolated:
                    receiver = type(controller.receiver)(
                        origin, public, plan, wait=controller.receiver.wait
                    )
                    fresh = replace(controller, receiver=receiver)
                    subject = fresh.receiver
                    if stage == "wait_receipt":
                        subject = subject.wait
                    isolated.setattr(
                        type(subject), "receipt", Mock(side_effect=Unconfirmed())
                    )
                    try:
                        with pytest.raises(Unconfirmed):
                            standing_boot(*args[:-1], fresh)
                        assert json.loads(capsys.readouterr().out) == {
                            "event": "standing_start_rejected",
                            "stage": stage,
                            "reason": "rejected",
                        }
                    finally:
                        fresh.receiver.close()
        for index in range(4):
            values = [origin, public, plan, b.boot]
            values[index] = "https://other.invalid" if index == 0 else "a" * 64
            assert wire.boot_receipt(*values) != expected
        controller.receiver.close()
        assert gate.controller.choice_relay.closed
    finally:
        pair.stopped.set_result(None)
        pair.batch.rig.clean()
