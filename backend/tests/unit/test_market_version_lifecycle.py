"""Replay the exact server-side market result after a disconnected save."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_market_versions import command_adapter, market_result
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.research_reports.market_price_changes import target_history
from game_market_intel.research_reports.market_version import LinkedMarketRecord
from game_market_intel.services.market_comparison import (
    MarketVersionUnavailable,
)
from game_market_intel.services.owned_market_versions import OwnedMarketVersions
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.market_versions import (
    PostgresqlMarketVersions,
)

if TYPE_CHECKING:
    from test_competition_bundle import saved
    from test_market_price_changes import BASELINE, READ_AT, UPDATE
else:
    from tests.unit.test_competition_bundle import saved
    from tests.unit.test_market_price_changes import BASELINE, READ_AT, UPDATE


@pytest.mark.parametrize("scope", ["prices", "price_chart"])
def test_save_and_reopen_after_new_run_without_replacing_reviewed_content(
    scope: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    original, _ = saved()
    owner = UUID(int=12)
    first, second = BASELINE.selection, UPDATE.selection
    latest = {v.report_id: v.run_id for v in (first, second)}
    stored: dict[str, bytes] = {}
    hashes = {
        (first.report_id, first.run_id): BASELINE.artifact_sha256,
        (second.report_id, second.run_id): UPDATE.artifact_sha256,
    }
    reads: list[tuple[str, UUID | None]] = []
    allowed = {first.report_id, second.report_id}
    history = target_history(original)
    assert history is not None
    service = OwnedStrategyService(Mock(), clock=lambda: history.retrieved_at)

    def read(account: UUID, report: str, *, run_id: UUID | None = None) -> StrategyView:
        assert account == owner
        if report not in allowed:
            raise PersistenceNotFoundError()
        reads.append((report, run_id))
        run = run_id or latest[report]
        return StrategyView(
            report.encode(),
            original,
            Mock(
                owner_user_id=owner,
                report_id=report,
                run_id=run,
                artifact_sha256=hashes[report, run],
            ),
            None,
        )

    monkeypatch.setattr(service, "read", read)
    sql = Mock()
    factory = MagicMock()
    uow = factory.return_value.__enter__.return_value
    uow.market_versions = PostgresqlMarketVersions(sql, owner, Mock())

    def execute(statement: object, values: dict[str, object]) -> Mock:
        if "save_market_difference(" in str(statement):
            digest = str(values["digest"])
            payload = {
                "baseline_id": values["baseline"],
                "update_id": values["update"],
                "method": values["method"],
                "baseline_original": values["left_original"],
                "update_original": values["right_original"],
                "baseline_run": str(values["left_run"]),
                "update_run": str(values["right_run"]),
                "baseline_result": values["left_result"],
                "update_result": values["right_result"],
                "result_sha256": digest,
                "saved_at": READ_AT.isoformat(),
            }
            stored.setdefault(digest, json.dumps(payload).encode())
            return Mock(scalar_one=Mock(return_value=READ_AT))
        assert "read_market_differences(" in str(statement)
        return Mock(
            scalars=Mock(
                return_value=[
                    row
                    for key, row in stored.items()
                    if values["digest"] in (None, key)
                ]
            )
        )

    sql.execute.side_effect = execute
    provider = Mock(
        side_effect=AssertionError("Replaying a difference invoked a model.")
    )
    runtime = BffStrategyRuntime(
        service, provider, market_versions=OwnedMarketVersions(factory)
    )
    check = Mock()

    def command(action: str, **fields: str) -> dict[str, object]:
        return market_result(
            owner,
            runtime,
            command_adapter.validate_python(
                {"action": action, "baseline_id": first.report_id, **fields}
            ),
            check,
        )

    pair = dict(scope=scope, update_id=second.report_id)
    preview = command("preview", **pair)
    digest = preview["version_sha256"]
    assert isinstance(digest, str) and preview["state"] == "ready" and not stored
    with pytest.raises(MarketVersionUnavailable):
        command("save", **pair, version_sha256="0" * 64)
    published = command("save", **pair, version_sha256=digest)
    assert command("save", **pair, version_sha256=digest) == published
    assert command("versions") == {
        "available": True,
        "versions": [published],
        "next_after": None,
    }
    assert (
        len(stored) == 1
        and b"observations" not in stored[digest]
        and b"figure" not in stored[digest]
    )
    later = UUID(int=345)
    latest[first.report_id] = later
    hashes[first.report_id, later] = "5" * 64
    assert command("preview", **pair)["version_sha256"] != digest
    assert command("save", version_sha256=digest, **pair)["version_sha256"] == digest
    reads.clear()
    reopened = command("reopen", version_sha256=digest)
    assert reopened["comparison"] == preview["comparison"]
    assert (
        reads
        == [(first.report_id, first.run_id), (second.report_id, second.run_id)] * 2
    )
    hashes[first.report_id, first.run_id] = "6" * 64
    with pytest.raises(MarketVersionUnavailable):
        command("reopen", version_sha256=digest)
    allowed.remove(second.report_id)
    with pytest.raises(PersistenceNotFoundError):
        command("reopen", version_sha256=digest)
    assert len(stored) == 1
    provider.assert_not_called()


def test_reader_command_cannot_supply_its_own_version_content() -> None:
    with pytest.raises(ValidationError):
        command_adapter.validate_python(
            {
                "action": "save",
                "baseline_id": BASELINE.selection.report_id,
                "update_id": UPDATE.selection.report_id,
                "scope": "events",
                "version_sha256": "a" * 64,
                "statements": [],
            }
        )
    with pytest.raises(ValidationError):
        LinkedMarketRecord.model_validate({"version": {}, "saved_at": READ_AT})
