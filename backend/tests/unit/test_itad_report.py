"""Existing request builders, publication and fixed profile; no provider network."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_itad_config import itad_configuration, itad_key
from game_market_intel.api.igdb_itad_price_report import (
    itad_run_data,
    itad_save_request,
)
from game_market_intel.config import AppSettings
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.published_results import (
    OPERATION_REPORT_FAMILY,
    AutomaticReportHistoryLineageRequest,
    normalize_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.selected_igdb_itad_report import (
    SelectedIgdbItadReportService,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
    IgdbItadGameProfileAdapter,
)
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.storage.errors import AutomaticReportHistoryValidationError
from game_market_intel.storage.report_history_local_json import (
    AutomaticReportHistoryStorage,
)
from tools.verification.itad_fixtures import KEY, NOW, SENTINEL, ItadFixture
from tools.verification.postgresql_foundation import LEGACY_REPORT_OPERATIONS

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel


def profile_inputs() -> dict[str, str]:
    return {
        "GMI_BFF_RESEARCH_MODE": "itad_price_selected",
        "GMI_BFF_REPORT_MODEL": LUNA_MODEL,
        "GMI_BFF_ITAD_API_KEY": KEY,
        "GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT": json.dumps(
            {
                "owner": "00000000-0000-4000-8000-000000000001",
                "start": NOW.isoformat().replace("+00:00", "Z"),
                "end": (NOW + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
                "policy": CURRENT_POLICY_VERSION,
                "query": "Synthetic Quest",
                "language": "en",
                "igdb": {"id": "1942", "title": "Synthetic Quest", "revision": "1"},
                "steam_app_id": "1145360",
                "country": "US",
                "shops": ["61", "35"],
                "platform": "Windows",
                "vouchers": "false",
                "contract": "selected_igdb_itad_price_snapshot_v1",
            }
        ),
    }


def selected() -> SelectedIgdbResearchReportRequest:
    return SelectedIgdbResearchReportRequest(
        igdb_id=1942,
        selected_title="Synthetic Quest",
        research_object_revision=1,
    )


def service(
    fixture: ItadFixture, model: SyntheticModel
) -> SelectedIgdbItadReportService:
    values: dict[str, Any] = {
        "_env_file": None,
        "GMI_RESEARCH_REPORT_PROVIDER": "openai",
        "OPENAI_API_KEY": "synthetic-model-key",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL": "synthetic-model",
    }
    settings = AppSettings(**values)
    return SelectedIgdbItadReportService(
        IgdbGameProfileSourceService(
            fixture,
            IdentityCredentials("synthetic-client", "synthetic-secret"),
            adapter=IgdbItadGameProfileAdapter(),
            utc_clock=lambda: NOW,
        ),
        ItadPriceSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(fixture.handle),
            utc_clock=lambda: NOW,
        ),
        settings,
        steam_app_id=fixture.app_id,
        openai_client=model,
    )


def test_actual_two_request_builders_isolate_itad_and_canonical_outer(
    tmp_path: Path,
) -> None:
    fixture, model = ItadFixture(), SyntheticModel()
    requests: list[dict[str, Any]] = []
    parse = model.parse

    def spy(**kwargs: Any) -> Any:
        requests.append(kwargs)
        assert len(fixture.requests) == 3
        return parse(**kwargs)

    model.parse = spy  # type: ignore[method-assign]
    result = asyncio.run(service(fixture, model).run(selected()))
    assert len(fixture.queries) == 1 and len(requests) == 2
    assert model.calls == ["extraction", "selection"]
    for request in requests:
        body = request["input"] + request["instructions"]
        assert "Synthetic Quest" in body
        for value in (
            SENTINEL,
            KEY,
            "89.123456789012",
            "affiliate=kept",
            "05:51:23",
            "price_evidence",
            "external_games",
        ):
            assert value not in body
    data, descriptor = itad_run_data(selected(), result)
    save = itad_save_request(data, descriptor, AutomaticReportHistoryLineageRequest())
    prepared = prepare_automatic_report_publication(save)
    assert b"89.123456789012" in prepared.report_json_bytes
    assert b"89.123456789012" in prepared.report_markdown_bytes
    assert b"selected_igdb_itad_price_snapshot_v1" in prepared.report_json_bytes
    assert b"ITAD price snapshot" in prepared.report_markdown_bytes
    local_root = tmp_path / "no-itad-fallback"
    with pytest.raises(AutomaticReportHistoryValidationError, match="PostgreSQL"):
        AutomaticReportHistoryStorage(local_root).save(
            normalize_published_automatic_report(save)
        )
    assert not local_root.exists()
    assert len(LEGACY_REPORT_OPERATIONS) == 7
    assert set(OPERATION_REPORT_FAMILY) == set(LEGACY_REPORT_OPERATIONS) | {
        "research_report_igdb_itad_price_snapshot_run",
        "research_report_igdb_opencritic_critic_evidence_run",
        "research_report_joint_game_evidence_run",
    }
    assert descriptor.binding == result.snapshot.binding
    assert "timestamp" not in descriptor.model_dump_json()
    assert "amount" not in descriptor.model_dump_json()
    changed = result.snapshot.model_copy(
        update={"retrieved_at": NOW + timedelta(minutes=1)}
    )
    assert changed != result.snapshot and descriptor.binding == changed.binding
    assert regeneration_scope_sha256(descriptor) == regeneration_scope_sha256(
        descriptor.model_copy()
    )


def test_unavailable_or_changed_mapping_never_calls_model() -> None:
    fixture, model = ItadFixture(), SyntheticModel()
    fixture.prices[0]["deals"] = []
    with pytest.raises(ItadSourceError, match="itad_unavailable"):
        asyncio.run(service(fixture, model).run(selected()))
    assert not model.calls
    fixture = ItadFixture()
    fixture.info["appid"] = None
    with pytest.raises(ItadSourceError, match="itad_identity_mismatch"):
        asyncio.run(service(fixture, model).run(selected()))
    assert not model.calls and len(fixture.requests) == 2


def test_profile_owner_revision_window_and_bounded_attempts() -> None:
    config = itad_configuration(profile_inputs())
    gate = ControlledResearchAdmission(config, lambda: NOW)
    owner = UUID("00000000-0000-4000-8000-000000000001")
    execution = gate.select(owner, "igdb_itad_price_snapshot", selected())
    assert execution.igdb_id == 1942
    gate.check(execution, owner)
    for bad in (
        selected().model_copy(update={"research_object_revision": 2}),
        selected().model_copy(update={"igdb_id": 2}),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.select(owner, "igdb_itad_price_snapshot", bad)
    with pytest.raises(ResearchCostUnavailable):
        gate.select(UUID(int=2), "igdb_itad_price_snapshot", selected())
    gate.consume_source_attempt(owner)
    gate.consume_source_attempt(owner)
    with pytest.raises(ResearchCostUnavailable):
        gate.consume_source_attempt(owner)
    inputs = profile_inputs()
    del inputs["GMI_BFF_ITAD_API_KEY"]
    assert itad_key(inputs, config) is None
