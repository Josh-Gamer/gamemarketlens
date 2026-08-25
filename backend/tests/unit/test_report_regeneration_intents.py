"""Unit contracts for single-use same-scope regeneration authority."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    IgdbGameProfileRegenerationDescriptor,
    IgdbMemberSourceReferenceDescriptor,
    IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
    IgdbSteamPlayerFeedbackRegenerationDescriptor,
    IgdbSteamStoreBrowserRegenerationDescriptor,
    IgdbSteamStoreRegenerationDescriptor,
    IgdbWikidataGameProfileRegenerationDescriptor,
    WikidataGameProfileRegenerationDescriptor,
    WikidataMemberSourceReferenceDescriptor,
    regeneration_scope_sha256,
)
from game_market_intel.services.report_regeneration_intents import (
    MAX_ACTIVE_REGENERATION_INTENTS,
    MAX_REGENERATION_INTENT_TOMBSTONES,
    REGENERATION_INTENT_TTL_SECONDS,
    RegenerationBrowserContextCoordinator,
    RegenerationIntentBinding,
    RegenerationIntentCoordinator,
    ReportRegenerationIntentError,
    execution_kind_for_operation,
)
from game_market_intel.services.report_regeneration_requests import (
    regeneration_descriptor_from_request,
    request_from_regeneration_descriptor,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    PAIRING_TTL_SECONDS,
    SteamBrowserResearchComposite,
)


class Clock:
    def __init__(self) -> None:
        self.monotonic = 100.0
        self.utc = datetime(2026, 8, 25, tzinfo=UTC)

    def monotonic_now(self) -> float:
        return self.monotonic

    def utc_now(self) -> datetime:
        return self.utc + timedelta(seconds=self.monotonic - 100.0)

    def advance(self, seconds: float) -> None:
        self.monotonic += seconds


class Tokens:
    def __init__(self) -> None:
        self.value = 0

    def __call__(self, size: int) -> bytes:
        self.value += 1
        return bytes([self.value]) * size


def _descriptor() -> IgdbGameProfileRegenerationDescriptor:
    return IgdbGameProfileRegenerationDescriptor(
        igdb_id=123,
        selected_title="Synthetic Quest",
        research_object_revision=7,
    )


def _binding(parent: int = 1) -> RegenerationIntentBinding:
    descriptor = _descriptor()
    execution_kind, capability = execution_kind_for_operation(descriptor.operation)
    return RegenerationIntentBinding(
        parent_report_id=f"report-{parent:012x}",
        research_object_id="game-111111111111",
        research_object_title="Synthetic Quest",
        generation_operation=descriptor.operation,
        report_family=descriptor.report_family,
        regeneration_descriptor=descriptor,
        scope_sha256="a" * 64,
        execution_kind=execution_kind,
        browser_capability=capability,
    )


def _coordinator(clock: Clock) -> RegenerationIntentCoordinator:
    return RegenerationIntentCoordinator(
        monotonic_clock=clock.monotonic_now,
        utc_clock=clock.utc_now,
        token_bytes=Tokens(),
    )


def test_intent_is_opaque_single_use_and_wrong_capability_does_not_consume() -> None:
    clock = Clock()
    coordinator = _coordinator(clock)
    issue = coordinator.create(_binding())

    assert len(issue.regeneration_intent_id) == 43
    assert issue.regeneration_intent_id not in repr(issue)
    assert issue.regeneration_intent_id not in repr(issue.binding)
    with pytest.raises(ReportRegenerationIntentError) as wrong:
        coordinator.consume(
            issue.regeneration_intent_id,
            execution_kind="browser_assisted",
            browser_capability="steam_store_profile",
        )
    assert wrong.value.category == "research_report_regeneration_intent_stale"

    assert (
        coordinator.consume(
            issue.regeneration_intent_id,
            execution_kind="direct",
        )
        == issue.binding
    )
    with pytest.raises(ReportRegenerationIntentError) as replay:
        coordinator.consume(issue.regeneration_intent_id, execution_kind="direct")
    assert replay.value.category == "research_report_regeneration_intent_replayed"
    assert issue.regeneration_intent_id not in replay.value.message


def test_cancel_restart_uniqueness_and_expiry_cleanup_are_fail_closed() -> None:
    clock = Clock()
    coordinator = _coordinator(clock)
    first = coordinator.create(_binding(1))
    second = coordinator.create(_binding(2))

    assert first.regeneration_intent_id != second.regeneration_intent_id
    assert first.issued_at == datetime(2026, 8, 25, tzinfo=UTC)
    assert first.expires_at == first.issued_at + timedelta(
        seconds=REGENERATION_INTENT_TTL_SECONDS
    )
    coordinator.cancel(first.regeneration_intent_id)
    with pytest.raises(ReportRegenerationIntentError) as cancelled:
        coordinator.cancel(first.regeneration_intent_id)
    assert cancelled.value.category == "research_report_regeneration_intent_replayed"

    restarted = _coordinator(clock)
    with pytest.raises(ReportRegenerationIntentError) as lost:
        restarted.consume(second.regeneration_intent_id, execution_kind="direct")
    assert lost.value.category == "research_report_regeneration_intent_stale"

    clock.advance(REGENERATION_INTENT_TTL_SECONDS)
    with pytest.raises(ReportRegenerationIntentError) as expired:
        coordinator.consume(second.regeneration_intent_id, execution_kind="direct")
    assert expired.value.category == "research_report_regeneration_intent_expired"
    clock.advance(REGENERATION_INTENT_TTL_SECONDS)
    with pytest.raises(ReportRegenerationIntentError) as cleaned:
        coordinator.consume(second.regeneration_intent_id, execution_kind="direct")
    assert cleaned.value.category == "research_report_regeneration_intent_stale"


def test_one_active_parent_expiry_and_bounded_process_capacity() -> None:
    clock = Clock()
    coordinator = _coordinator(clock)
    first = coordinator.create(_binding())
    with pytest.raises(ReportRegenerationIntentError) as duplicate:
        coordinator.create(_binding())
    assert duplicate.value.category == "research_report_regeneration_unavailable"

    clock.advance(REGENERATION_INTENT_TTL_SECONDS)
    with pytest.raises(ReportRegenerationIntentError) as expired:
        coordinator.consume(first.regeneration_intent_id, execution_kind="direct")
    assert expired.value.category == "research_report_regeneration_intent_expired"

    coordinator = _coordinator(Clock())
    for parent in range(1, MAX_ACTIVE_REGENERATION_INTENTS + 1):
        coordinator.create(_binding(parent))
    with pytest.raises(ReportRegenerationIntentError) as full:
        coordinator.create(_binding(MAX_ACTIVE_REGENERATION_INTENTS + 1))
    assert full.value.category == "research_report_regeneration_unavailable"

    ledger_clock = Clock()
    coordinator = _coordinator(ledger_clock)
    for parent in range(1, 101):
        issue = coordinator.create(_binding(parent))
        coordinator.consume(issue.regeneration_intent_id, execution_kind="direct")
    active_slots = MAX_REGENERATION_INTENT_TOMBSTONES - 100
    for parent in range(101, 101 + active_slots):
        coordinator.create(_binding(parent))
    with pytest.raises(ReportRegenerationIntentError) as ledger_full:
        coordinator.create(_binding(101 + active_slots))
    assert ledger_full.value.category == "research_report_regeneration_unavailable"


def test_concurrent_consumers_have_exactly_one_winner() -> None:
    clock = Clock()
    coordinator = _coordinator(clock)
    issue = coordinator.create(_binding())

    def consume() -> str:
        try:
            coordinator.consume(issue.regeneration_intent_id, execution_kind="direct")
        except ReportRegenerationIntentError as error:
            return error.category
        return "consumed"

    with ThreadPoolExecutor(max_workers=16) as executor:
        outcomes = list(executor.map(lambda _index: consume(), range(16)))
    assert outcomes.count("consumed") == 1
    assert outcomes.count("research_report_regeneration_intent_replayed") == 15


def test_browser_pairing_context_is_capability_isolated_and_single_use() -> None:
    clock = Clock()
    descriptor = IgdbSteamStoreBrowserRegenerationDescriptor(
        igdb_id=123,
        selected_title="Synthetic Quest",
        steam_app_id=456,
        steam_expected_title="Synthetic Quest",
        research_object_revision=7,
    )
    binding = RegenerationIntentBinding(
        parent_report_id="report-111111111111",
        research_object_id="game-111111111111",
        research_object_title="Synthetic Quest",
        generation_operation=descriptor.operation,
        report_family=descriptor.report_family,
        regeneration_descriptor=descriptor,
        scope_sha256="b" * 64,
        execution_kind="browser_assisted",
        browser_capability="steam_store_profile",
    )
    composite = SteamBrowserResearchComposite(
        igdb_id=123,
        selected_title="Synthetic Quest",
        steam_app_id=456,
        steam_expected_title="Synthetic Quest",
        research_object_revision=7,
    )
    coordinator = RegenerationBrowserContextCoordinator(
        monotonic_clock=clock.monotonic_now
    )
    coordinator.bind("pairing-safe", binding, composite, "steam_store_profile")
    with pytest.raises(ReportRegenerationIntentError) as cross_capability:
        coordinator.validate(
            "pairing-safe",
            browser_capability="player_feedback",
            composite=composite,
        )
    assert cross_capability.value.category == (
        "research_report_regeneration_intent_stale"
    )
    assert (
        coordinator.validate(
            "pairing-safe",
            browser_capability="steam_store_profile",
            composite=composite,
        ).binding
        == binding
    )
    assert coordinator.consume("pairing-safe").binding == binding
    with pytest.raises(ReportRegenerationIntentError):
        coordinator.consume("pairing-safe")

    coordinator.bind("pairing-old", binding, composite, "steam_store_profile")
    coordinator.bind("pairing-fresh", binding, composite, "steam_store_profile")
    with pytest.raises(ReportRegenerationIntentError):
        coordinator.validate(
            "pairing-old",
            browser_capability="steam_store_profile",
            composite=composite,
        )
    assert (
        coordinator.validate(
            "pairing-fresh",
            browser_capability="steam_store_profile",
            composite=composite,
        ).binding
        == binding
    )
    clock.advance(PAIRING_TTL_SECONDS)
    with pytest.raises(ReportRegenerationIntentError):
        coordinator.validate(
            "pairing-fresh",
            browser_capability="steam_store_profile",
            composite=composite,
        )


@pytest.mark.parametrize(
    "descriptor",
    (
        IgdbGameProfileRegenerationDescriptor(
            igdb_id=123,
            selected_title="Synthetic Quest",
            research_object_revision=7,
        ),
        WikidataGameProfileRegenerationDescriptor(
            wikidata_qid="Q123",
            selected_title="Synthetic Quest",
            selected_match_id="gim-111111111111",
            aggregation_revision="agr-111111111111",
            selection_revision=7,
            requested_language="en",
        ),
        IgdbWikidataGameProfileRegenerationDescriptor(
            selected_match_id="gim-111111111111",
            selected_title="Synthetic Quest",
            match_classification="strong_match",
            aggregation_revision="agr-111111111111",
            selection_revision=7,
            member_source_references=(
                WikidataMemberSourceReferenceDescriptor(
                    provider="wikidata",
                    record_id="pir-111111111111",
                    provider_record_id="Q123",
                    selected_record_title="Synthetic Quest",
                ),
                IgdbMemberSourceReferenceDescriptor(
                    provider="igdb",
                    record_id="pir-222222222222",
                    provider_record_id=123,
                    selected_record_title="Synthetic Quest",
                ),
            ),
            requested_language="en",
        ),
        IgdbSteamStoreRegenerationDescriptor(
            igdb_id=123,
            selected_title="Synthetic Quest",
            steam_app_id=456,
            steam_expected_title="Synthetic Quest",
            research_object_revision=7,
        ),
        IgdbSteamStoreBrowserRegenerationDescriptor(
            igdb_id=123,
            selected_title="Synthetic Quest",
            steam_app_id=456,
            steam_expected_title="Synthetic Quest",
            research_object_revision=7,
        ),
        IgdbSteamPlayerFeedbackRegenerationDescriptor(
            igdb_id=123,
            selected_title="Synthetic Quest",
            steam_app_id=456,
            steam_expected_title="Synthetic Quest",
            research_object_revision=7,
        ),
        IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor(
            igdb_id=123,
            selected_title="Synthetic Quest",
            steam_app_id=456,
            steam_expected_title="Synthetic Quest",
            research_object_revision=7,
        ),
    ),
)
def test_all_seven_descriptors_reconstruct_exactly(
    descriptor: AutomaticReportRegenerationDescriptor,
) -> None:
    request = request_from_regeneration_descriptor(descriptor)
    rebuilt = regeneration_descriptor_from_request(request, descriptor.operation)
    assert rebuilt == descriptor
    assert rebuilt.operation == descriptor.operation
    assert rebuilt.report_family == descriptor.report_family
    assert regeneration_scope_sha256(rebuilt) == regeneration_scope_sha256(descriptor)
    if isinstance(descriptor, IgdbWikidataGameProfileRegenerationDescriptor):
        assert isinstance(request, SelectedIgdbWikidataResearchReportRequest)
        assert [member.provider for member in request.member_source_references] == [
            "wikidata",
            "igdb",
        ]
