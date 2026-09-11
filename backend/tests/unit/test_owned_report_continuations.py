"""Isolation, one-use transitions, bounded bookkeeping and failing clocks."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import pytest

from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)
from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
    OwnedReportContinuationRegistry,
)
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_game_profile_descriptor,
    build_igdb_steam_store_browser_descriptor,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationIntentBinding,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_PROTOCOL,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)

OWNER, SESSION = UUID(int=1), UUID(int=2)
COMPOSITE = SteamBrowserResearchComposite(
    1942, "Synthetic Quest", 1145360, "Synthetic Quest", 1
)


class Clock:
    def __init__(self) -> None:
        self.value = 100.0

    def monotonic(self) -> float:
        return self.value

    def utc(self) -> datetime:
        return datetime(2026, 9, 11, tzinfo=UTC) + timedelta(seconds=self.value)


def registry() -> tuple[OwnedReportContinuationRegistry, Clock]:
    clock = Clock()
    return OwnedReportContinuationRegistry(
        monotonic_clock=clock.monotonic, utc_clock=clock.utc
    ), clock


def initial(
    r: OwnedReportContinuationRegistry, owner: UUID = OWNER, session: UUID = SESSION
) -> SteamBrowserSubmission:
    coordinator = r.new_handoff()
    coordinator.register_eligibility(COMPOSITE)
    r.retain_initial_eligibility(
        owner, session, "steam_store_profile", COMPOSITE, coordinator
    )
    issue = r.begin_initial(owner, session, "steam_store_profile", COMPOSITE)
    return SteamBrowserSubmission(
        COMPOSITE,
        issue.pairing_id,
        issue.pairing_token,
        issue.bridge_nonce,
        CAPTURE_PROTOCOL,
        "https://store.steampowered.com/app/1145360/",
    )


def cancel_request(
    submission: SteamBrowserSubmission,
) -> SteamBrowserHandoffCancelRequest:
    return SteamBrowserHandoffCancelRequest.model_validate(
        dict(
            handoff_stage="cancel",
            **submission.composite.ordered_dict(),
            pairing_id=submission.pairing_id,
            pairing_token=submission.pairing_token,
            bridge_nonce=submission.bridge_nonce,
            cancel_reason="user_cancelled",
        )
    )


def binding(browser: bool = False, n: int = 1) -> RegenerationIntentBinding:
    descriptor = (
        build_igdb_steam_store_browser_descriptor(COMPOSITE)
        if browser
        else build_igdb_game_profile_descriptor(
            SelectedIgdbResearchReportRequest(
                igdb_id=1942,
                selected_title="Synthetic Quest",
                research_object_revision=1,
            )
        )
    )
    return RegenerationIntentBinding(
        f"report-{n:012x}",
        "game-0123456789ab",
        "Synthetic Quest",
        descriptor.operation,
        descriptor.report_family,
        descriptor,
        regeneration_scope_sha256(descriptor),
        "browser_assisted" if browser else "direct",
        "steam_store_profile" if browser else None,
    )


@pytest.mark.parametrize(
    "probe", ["owner", "session", "purpose", "capability", "composite"]
)
def test_wrong_binding_does_not_consume_cancel_or_extend(probe: str) -> None:
    r, clock = registry()
    item = initial(r)
    expires = r._records[0].expires
    owner = UUID(int=9) if probe == "owner" else OWNER
    session = UUID(int=9) if probe == "session" else SESSION
    purpose: Literal["initial", "regeneration"] = (
        "regeneration" if probe == "purpose" else "initial"
    )
    capability: Literal["steam_store_profile", "player_feedback"] = (
        "player_feedback" if probe == "capability" else "steam_store_profile"
    )
    shown = (
        replace(item, composite=replace(COMPOSITE, research_object_revision=2))
        if probe == "composite"
        else item
    )
    with pytest.raises(ContinuationUnavailable):
        r.claim_submission(owner, session, purpose, capability, shown)
    if probe != "composite":
        with pytest.raises(ContinuationUnavailable):
            r.cancel(owner, session, purpose, capability, cancel_request(item))
    clock.value += 1
    assert r._records[0].expires == expires
    flow = r.claim_submission(OWNER, SESSION, "initial", "steam_store_profile", item)
    assert flow.handoff is not None
    flow.handoff.consume_submission(item)
    r.finish(flow)
    assert flow.handoff is None and flow.binding is None and flow.owner is None
    with pytest.raises(ContinuationUnavailable):
        r.claim_submission(OWNER, SESSION, "initial", "steam_store_profile", item)


def test_no_grant_forged_coordinator_and_expired_initial() -> None:
    r, clock = registry()
    with pytest.raises(ContinuationUnavailable):
        r.begin_initial(OWNER, SESSION, "steam_store_profile", COMPOSITE)
    coordinator = r.new_handoff()
    with pytest.raises(ContinuationUnavailable):
        r.retain_initial_eligibility(
            OWNER, SESSION, "steam_store_profile", COMPOSITE, coordinator
        )
    coordinator.register_eligibility(COMPOSITE)
    r.retain_initial_eligibility(
        OWNER, SESSION, "steam_store_profile", COMPOSITE, coordinator
    )
    with pytest.raises(ContinuationUnavailable):
        r.begin_initial(
            OWNER,
            SESSION,
            "steam_store_profile",
            replace(COMPOSITE, research_object_revision=2),
        )
    clock.value += 300
    with pytest.raises(ContinuationUnavailable):
        r.begin_initial(OWNER, SESSION, "steam_store_profile", COMPOSITE)


def test_pairing_gets_own_ttl_and_busy_does_not_replace() -> None:
    r, clock = registry()
    coordinator = r.new_handoff()
    coordinator.register_eligibility(COMPOSITE)
    r.retain_initial_eligibility(
        OWNER, SESSION, "steam_store_profile", COMPOSITE, coordinator
    )
    clock.value += 299
    issue = r.begin_initial(OWNER, SESSION, "steam_store_profile", COMPOSITE)
    assert r._records[0].expires == clock.value + 600
    other = r.new_handoff()
    other.register_eligibility(COMPOSITE)
    with pytest.raises(ContinuationUnavailable) as error:
        r.retain_initial_eligibility(
            OWNER, SESSION, "steam_store_profile", COMPOSITE, other
        )
    assert error.value.status == 429 and r._records[0].opaque_id == issue.pairing_id


@pytest.mark.parametrize("cancel_first", [True, False])
def test_cancel_and_claim_have_deterministic_order(cancel_first: bool) -> None:
    r, _ = registry()
    item = initial(r)
    if cancel_first:
        r.cancel(OWNER, SESSION, "initial", "steam_store_profile", cancel_request(item))
        with pytest.raises(ContinuationUnavailable):
            r.claim_submission(OWNER, SESSION, "initial", "steam_store_profile", item)
    else:
        flow = r.claim_submission(
            OWNER, SESSION, "initial", "steam_store_profile", item
        )
        with pytest.raises(ContinuationUnavailable):
            r.cancel(
                OWNER, SESSION, "initial", "steam_store_profile", cancel_request(item)
            )
        r.finish(flow)


def test_two_concurrent_submissions_claim_at_most_once() -> None:
    r, _ = registry()
    item = initial(r)

    def claim() -> bool:
        try:
            r.claim_submission(OWNER, SESSION, "initial", "steam_store_profile", item)
            return True
        except ContinuationUnavailable:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: claim(), range(2))) == [False, True]
    assert sum(record.state == "claimed" for record in r._records) == 1


@pytest.mark.parametrize("browser", [True, False])
def test_intent_owner_session_endpoint_and_replay(browser: bool) -> None:
    r, _ = registry()
    bound = binding(browser)
    issue = r.create_intent(OWNER, SESSION, bound)
    kind, cap = bound.execution_kind, bound.browser_capability
    for owner, session in [(UUID(int=3), SESSION), (OWNER, UUID(int=3))]:
        with pytest.raises(ContinuationUnavailable):
            r.claim_intent(owner, session, issue.regeneration_intent_id, kind, cap)
    with pytest.raises(ContinuationUnavailable):
        r.claim_intent(
            OWNER,
            SESSION,
            issue.regeneration_intent_id,
            "direct" if browser else "browser_assisted",
        )
    flow = r.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, kind, cap)
    if browser:
        paired = r.begin_regeneration(flow, COMPOSITE)
        item = SteamBrowserSubmission(
            COMPOSITE,
            paired.pairing_id,
            paired.pairing_token,
            paired.bridge_nonce,
            CAPTURE_PROTOCOL,
            "",
        )
        with pytest.raises(ContinuationUnavailable):
            r.claim_submission(OWNER, SESSION, "initial", "steam_store_profile", item)
        child = r.claim_submission(
            OWNER, SESSION, "regeneration", "steam_store_profile", item
        )
        assert child.binding == bound
        r.finish(child)
    r.finish(flow)
    with pytest.raises(ContinuationUnavailable):
        r.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, kind, cap)


def test_parent_index_is_session_scoped_and_active_limit_is_global() -> None:
    r, _ = registry()
    for n in range(32):
        r.create_intent(OWNER, UUID(int=n + 2), binding())
    with pytest.raises(ContinuationUnavailable) as rejected:
        r.create_intent(UUID(int=90), UUID(int=91), binding())
    assert rejected.value.status == 429
    assert len(r._records) == 32


def test_total_bookkeeping_does_not_evict_replay_and_cancel_needs_no_capacity() -> None:
    r, _ = registry()
    active = initial(r)
    for n in range(127):
        item = initial(r, UUID(int=n + 100))
        r.cancel(
            UUID(int=n + 100),
            SESSION,
            "initial",
            "steam_store_profile",
            cancel_request(item),
        )
    assert len(r._records) == 128
    with pytest.raises(ContinuationUnavailable) as rejected:
        initial(r, UUID(int=9999))
    assert rejected.value.status == 429
    r.cancel(OWNER, SESSION, "initial", "steam_store_profile", cancel_request(active))
    assert len(r._records) == 128
    assert all(
        record.handoff is None and record.binding is None for record in r._records
    )


def test_inflight_survives_expiry_and_shutdown_refuses_to_drop_it() -> None:
    r, clock = registry()
    item = initial(r)
    flow = r.claim_submission(OWNER, SESSION, "initial", "steam_store_profile", item)
    clock.value += 5000
    r.create_intent(UUID(int=8), SESSION, binding())
    assert flow in r._records and flow.handoff is not None
    with pytest.raises(ContinuationUnavailable):
        r.close()
    r.finish(flow)
    r.close()
    assert not r._records
    with pytest.raises(ContinuationUnavailable):
        r.create_intent(OWNER, SESSION, binding())


@pytest.mark.parametrize("value", [-1.0, float("nan"), float("inf"), 99.0])
def test_clock_failure_latches_closed(value: float) -> None:
    r, clock = registry()
    clock.value = value
    with pytest.raises(ContinuationUnavailable):
        r.create_intent(OWNER, SESSION, binding())
    clock.value = 1000.0
    with pytest.raises(ContinuationUnavailable):
        r.create_intent(OWNER, SESSION, binding())


def test_concurrent_direct_intent_consumes_at_most_once() -> None:
    r, _ = registry()
    issue = r.create_intent(OWNER, SESSION, binding())

    def claim() -> bool:
        try:
            r.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, "direct")
            return True
        except ContinuationUnavailable:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: claim(), range(2))) == [False, True]
    flow = next(record for record in r._records if record.state == "claimed")
    r.finish(flow)


def test_browser_intent_reserves_total_slot_until_pairing_or_failure() -> None:
    r, _ = registry()
    for n in range(126):
        item = initial(r, UUID(int=n + 100))
        r.cancel(
            UUID(int=n + 100),
            SESSION,
            "initial",
            "steam_store_profile",
            cancel_request(item),
        )
    issue = r.create_intent(OWNER, SESSION, binding(True))
    flow = r.claim_intent(
        OWNER,
        SESSION,
        issue.regeneration_intent_id,
        "browser_assisted",
        "steam_store_profile",
    )
    assert len(r._records) == 127 and flow.reserved_pairing
    with pytest.raises(ContinuationUnavailable) as error:
        r.create_intent(UUID(int=999), SESSION, binding())
    assert error.value.status == 429 and flow.state == "claimed"
    paired = r.begin_regeneration(flow, COMPOSITE)
    assert len(r._records) == 128 and str(flow.state) == "terminal"
    child = r._records[-1]
    assert child.opaque_id == paired.pairing_id and child.state == "pairing"
    assert sum(record.handoff is not None for record in r._records) == 1
    assert sum(record.intent is not None for record in r._records) == 0
    r.close()


@pytest.mark.parametrize("bad", ["naive", "regression", "exception"])
def test_utc_clock_failure_is_latched_without_reopening_flows(bad: str) -> None:
    now = datetime(2026, 9, 11, tzinfo=UTC)
    current = [now]
    failed = [False]

    def utc() -> datetime:
        if failed[0]:
            raise ValueError("private clock material")
        return current[0]

    r = OwnedReportContinuationRegistry(monotonic_clock=lambda: 100.0, utc_clock=utc)
    issue = r.create_intent(OWNER, SESSION, binding())
    if bad == "exception":
        failed[0] = True
    else:
        current[0] = (
            now.replace(tzinfo=None) if bad == "naive" else now - timedelta(seconds=1)
        )
    with pytest.raises(ContinuationUnavailable) as error:
        r.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, "direct")
    assert error.value.status == 503 and "private" not in str(error.value)
    failed[0], current[0] = False, now
    with pytest.raises(ContinuationUnavailable):
        r.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, "direct")
    r.close()


def test_registry_metadata_and_representations_are_private() -> None:
    from dataclasses import fields, is_dataclass
    from typing import Any

    r, _ = registry()
    item = initial(r)
    r.create_intent(UUID(int=8), SESSION, binding())
    names: set[str] = set()
    strings: list[str] = []
    seen: set[int] = set()

    def visit(value: Any) -> None:
        if id(value) in seen:
            return
        seen.add(id(value))
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, (list, tuple, set)):
            for child in value:
                visit(child)
        elif isinstance(value, dict):
            for name, child in value.items():
                names.add(str(name))
                visit(child)
        elif is_dataclass(value) and not isinstance(value, type):
            for field in fields(value):
                names.add(field.name)
                visit(getattr(value, field.name))
        elif type(value).__module__.startswith("game_market_intel"):
            for name, child in vars(value).items():
                names.add(name)
                visit(child)

    visit(r._records)
    assert not names & {
        "page_html",
        "raw_reviews",
        "session_token",
        "csrf_token",
        "credentials",
        "report_json_bytes",
        "report_markdown_bytes",
        "report",
    }
    assert not any(value.startswith(("s1.", "c1.")) for value in strings)
    visible = repr(r) + "".join(repr(record) for record in r._records)
    for private in (
        str(OWNER),
        str(SESSION),
        COMPOSITE.selected_title,
        item.pairing_id,
        item.pairing_token,
        item.bridge_nonce,
    ):
        assert private not in visible
    r.close()
    assert not r._records


def test_expired_and_process_lost_intents_are_unavailable() -> None:
    r, clock = registry()
    issue = r.create_intent(OWNER, SESSION, binding())
    fresh, _ = registry()
    with pytest.raises(ContinuationUnavailable):
        fresh.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, "direct")
    clock.value += 600
    with pytest.raises(ContinuationUnavailable):
        r.claim_intent(OWNER, SESSION, issue.regeneration_intent_id, "direct")
