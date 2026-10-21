"""Synthetic custody, tampering and finite-identity checks for queued commands."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.product_job_commands import (
    COMMAND_BYTES,
    QueuedSteamProjection,
    ReportJobCommand,
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.joint_contract import JointStop, digest
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.services.joint_steam_supplement import (
    JointSteamSupplementRegistry,
    JointSupplementPairing,
    PreparedSteamSupplement,
)
from game_market_intel.services.steam_browser_handoff import SteamBrowserHandoffError

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, manifest, proof, scope
    from test_joint_steam_supplement import PAGE, begin, submit
else:
    from tests.unit.test_joint_game_evidence import NOW, manifest, proof, scope
    from tests.unit.test_joint_steam_supplement import PAGE, begin, submit


def report() -> StoredProductCommand:
    return StoredProductCommand(
        command=ReportJobCommand(
            identity=manifest(scope(("igdb", "steam_store"))),
            report_language="zh-CN",
        )
    )


def test_stored_identity_does_not_get_a_new_deadline_on_rehydration() -> None:
    original = report()
    value = StoredProductCommand.decode(original.encoded(), original.sha256)
    assert value == original
    value.require_identity_current(NOW)
    with pytest.raises(JointStop, match="identity_admission"):
        value.require_identity_current(NOW + timedelta(hours=1))
    assert isinstance(value.command, ReportJobCommand)
    assert value.command.identity.expires_at == NOW + timedelta(hours=1)


@pytest.mark.parametrize("competition", [False, True])
def test_strategy_and_translation_keep_original_and_retry_bindings(
    competition: bool,
) -> None:
    request_type = CompetitionRequest if competition else StrategyRequest
    request = request_type.model_validate(
        {
            "purpose": "Synthetic saved evidence comparison",
            "platform": "Windows",
            "region": "US",
            "as_of": NOW,
            "selections": (
                {
                    "report_id": "report-123456abcdef",
                    "original_sha256": "a" * 64,
                    "role": "target",
                    "selection_reason": "Selected original",
                },
            ),
        }
    )
    commands = (
        StrategyJobCommand(request=request, prior_attempt=UUID(int=16)),
        TranslationJobCommand(
            report_id="report-123456abcdef",
            original_sha256="b" * 64,
            language="zh-TW",
            mode="retry",
            prior_attempt=UUID(int=17),
        ),
    )
    for command in commands:
        stored = StoredProductCommand(command=command)
        recovered = StoredProductCommand.decode(stored.encoded(), stored.sha256)
        assert recovered == stored
        assert type(recovered.command) is type(command)
        if isinstance(recovered.command, StrategyJobCommand):
            assert type(recovered.command.request) is request_type


@pytest.mark.parametrize("slug", ["", "Clockwork_Orchard/"])
def test_consumed_pairing_becomes_only_verified_projection(slug: str) -> None:
    selected = scope(("steam_store",))
    registry = JointSteamSupplementRegistry(lambda: NOW, lambda: 0)
    with authorization_scope(proof()):
        pair = registry.act(selected, begin())
        assert isinstance(pair, JointSupplementPairing)
        page = PAGE.replace("/app/123456/", "/app/123456/" + slug)
        prepared = registry.act(selected, submit(pair, page))
        assert isinstance(prepared, PreparedSteamSupplement)
        projection = QueuedSteamProjection.from_prepared(prepared)
        stored = StoredProductCommand(
            command=ReportJobCommand(
                identity=manifest(selected),
                report_language="zh-CN",
                steam_projection_sha256=digest(projection.model_dump(mode="json")),
            ),
            steam_projection=projection,
        )
        recovered = StoredProductCommand.decode(stored.encoded(), stored.sha256)
        assert recovered.steam_projection is not None
        assert recovered.steam_projection.prepared() == prepared
        for forbidden in (
            pair.pairing_token,
            "page_html",
            "pairing_token",
            "bridge_nonce",
            "<html",
            "credential_digest",
            "password",
        ):
            assert forbidden not in stored.encoded().decode()
        assert prepared.projection.short_description not in repr(stored)
        with pytest.raises(SteamBrowserHandoffError):
            registry.act(selected, submit(pair))
        with pytest.raises(ValueError, match="binding differs"):
            QueuedSteamProjection.from_prepared(
                replace(
                    prepared,
                    projection=replace(prepared.projection, steam_app_id=999),
                )
            )
        changed = projection.model_dump(mode="json")
        changed["about_text"] = "Changed synthetic evidence."
        with pytest.raises(ValidationError, match="integrity differs"):
            QueuedSteamProjection.model_validate_json(json.dumps(changed))
        for invalid in (
            "https://store.steampowered.com/app/999/",
            "https://user@store.steampowered.com/app/123456/",
            "http://store.steampowered.com/app/123456/",
            "https://store.steampowered.com/app/123456/?query=1",
        ):
            changed = projection.model_dump(mode="json")
            changed["canonical_source_url"] = invalid
            changed["provenance"]["content_sha256"] = digest(
                replace(
                    prepared.projection, canonical_source_url=invalid
                ).canonical_dict()
            )
            with pytest.raises(ValidationError, match="confirmed AppID"):
                QueuedSteamProjection.model_validate_json(json.dumps(changed))


@pytest.mark.parametrize("field", ["password", "cookie", "page_html", "pairing_token"])
def test_non_allowlisted_private_fields_are_rejected_without_echo(field: str) -> None:
    content = report().model_dump(mode="json")
    command = content["command"]
    command[field] = "synthetic-private-value"
    raw = json.dumps(content).encode()
    with pytest.raises(ValueError) as caught:
        StoredProductCommand.decode(raw, hashlib.sha256(raw).hexdigest())
    assert str(caught.value) == "Stored product input is unavailable."
    assert "synthetic-private-value" not in repr(caught.value)


def test_hash_mismatch_duplicate_keys_and_oversize_are_rejected() -> None:
    original = report()
    content = original.encoded()
    for raw, digest_value in (
        (content, "0" * 64),
        (content + b" ", original.sha256),
        (
            content.replace(
                b'"kind":"report"', b'"kind":"translation","kind":"report"'
            ),
            None,
        ),
        (b" " * (COMMAND_BYTES + 256 * 1024 + 1025), None),
    ):
        with pytest.raises(ValueError, match="Stored product input is unavailable"):
            StoredProductCommand.decode(
                raw, digest_value or hashlib.sha256(raw).hexdigest()
            )


def test_missing_or_unrelated_steam_projection_cannot_be_accepted() -> None:
    command = report().command
    assert isinstance(command, ReportJobCommand)
    changed = command.model_copy(update={"steam_projection_sha256": "b" * 64})
    with pytest.raises(ValidationError, match="input is missing"):
        StoredProductCommand(command=changed)
