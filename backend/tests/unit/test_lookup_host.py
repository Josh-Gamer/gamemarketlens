"""The held endpoint accepts evidence, never authority from the client."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr

from game_market_intel import igdb_maintenance
from game_market_intel.api.bff_joint_config import IGDB_KEYS, JointKeySource
from game_market_intel.api.bff_lookup_host import Packet, for_boot
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.lookup_catalog import CONTRACT

if TYPE_CHECKING:
    import test_experiment_quiescence as cuts
    import test_lookup_register as enrollment
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit import test_lookup_register as enrollment

_BUILD = "b" * 40
_PATH = "/api/v1/quality-study/exact-lookup"


def _plan(owner: UUID, trial: UUID, env: pytest.MonkeyPatch) -> Packet:
    ref, turn, origin = uuid4(), uuid4(), uuid4()
    base = canonical_sha256

    def build(hold: str) -> Packet:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                cuts, "digest", lambda v: hold if v == "one interval" else base(v)
            )
            patch.setattr(enrollment, "uuid4", iter((ref, turn)).__next__)
            spec, book = enrollment.manifest(
                patch, _BUILD, owner, origin, "3" * 64, "4" * 64
            )
            return Packet(manifest=spec, review=book, title="Synthetic Meadow")

    policy = igdb_maintenance.IssuanceHold()
    env.setattr(igdb_maintenance, "issuance", policy)
    pin = build("5" * 64).pin(trial)
    return build(json.loads(policy.bind(pin))["reference"])


def test_moving_title_trial_turn_time_or_review_blocks_before_dispatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, trial = uuid4(), uuid4()
    packet = _plan(owner, trial, monkeypatch)
    instant = packet.manifest.order.authorized
    packet.check(trial, instant)
    with pytest.raises(Unconfirmed):
        packet.check(uuid4(), instant)
    with pytest.raises(Unconfirmed):
        packet.check(trial, packet.manifest.order.deadline)
    for changes in (
        {"title": "Different game"},
        {"manifest": replace(packet.manifest, turn=uuid4())},
        {"review": packet.review.model_copy(update={"authority": "e" * 64})},
    ):
        with pytest.raises(Unconfirmed):
            packet.model_copy(update=changes).check(trial, instant)


def test_only_held_sc128_boot_announces_two_fresh_commitments(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hold = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    keys = JointKeySource(
        {RELEASE: _BUILD, IGDB_KEYS[0]: "synthetic", IGDB_KEYS[1]: "synthetic"}
    )
    auth = SecretStr("synthetic-login")
    engine = Mock(echo=False, hide_parameters=True)
    probe = Mock(side_effect=[Unconfirmed(), None, None])
    monkeypatch.setattr("game_market_intel.api.bff_lookup_host.check_admission", probe)
    trial = uuid4()
    assert not for_boot({CONTRACT}, trial, keys, engine, auth)
    hold = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    hold.bind("7" * 64)
    assert not for_boot({"previous"}, trial, keys, engine, auth)
    assert not capsys.readouterr().out
    probe.assert_not_called()
    assert not for_boot({CONTRACT}, trial, keys, engine, auth)
    assert json.loads(capsys.readouterr().out) == {
        "event": "lookup_boot",
        "admitted": False,
    }
    first = for_boot({CONTRACT}, trial, keys, engine, auth)
    assert first is not None
    log = json.loads(capsys.readouterr().out)
    assert log == dict(
        event="lookup_boot", build=_BUILD, admitted=True, **first.commitments()
    )
    second = for_boot({CONTRACT}, trial, keys, engine, auth)
    assert second is not None
    pins = set(first.commitments().values()) | set(second.commitments().values())
    assert len(pins) == 4


def test_held_post_requires_csrf_exact_owner_and_unambiguous_packet(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey
) -> None:
    host = Mock()

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(Mock(), Mock(), exact_lookup=host),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        assert _PATH not in memory.app_for(provider).openapi()["paths"]
        foreign = _plan(uuid4(), uuid4(), monkeypatch)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            packet = _plan(owner, uuid4(), monkeypatch)
            body = packet.model_dump(mode="json")
            assert (
                await client.post(_PATH, json=body, headers=SAME_ORIGIN)
            ).status_code == 403
            assert (
                await client.post(
                    _PATH, json=foreign.model_dump(mode="json"), headers=headers
                )
            ).status_code == 403
            assert (
                await client.post(_PATH, json=body | {"override": 1}, headers=headers)
            ).status_code == 400
            assert (
                await client.post(_PATH + "?retry=1", json=body, headers=headers)
            ).status_code == 400
            host.run.assert_not_called()
            response = await client.post(_PATH, json=body, headers=headers)
            assert response.status_code == 200
            assert response.json()["data"] == {
                "status": "closed",
                "clearance": packet.manifest.order.clearance,
            }
            host.run.assert_called_once()
            assert host.run.call_args.args[:2] == (packet, owner)

    asyncio.run(run())
