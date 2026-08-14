from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime

import pytest

from game_market_intel.services.steam_browser_handoff import (
    CAPTURE_METHOD,
    CAPTURE_PROTOCOL,
    ELIGIBILITY_TTL_SECONDS,
    PAIRING_TTL_SECONDS,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffCoordinator,
    SteamBrowserHandoffError,
    SteamBrowserHandoffSubmitRequest,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)
from game_market_intel.sources.steam_store_browser_capsule import (
    SteamBrowserPageError,
    validate_steam_browser_product_page_url,
    validate_steam_store_browser_capsule,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_redirect import (
    classify_steam_store_redirect,
)
from game_market_intel.sources.steam_store_transport import SteamStoreHttpResponse

APP_ID = 1_145_360
COMPOSITE = SteamBrowserResearchComposite(
    igdb_id=1_942,
    selected_title="Hades",
    steam_app_id=APP_ID,
    steam_expected_title="Hades",
    research_object_revision=7,
)
FINAL_URL = f"https://store.steampowered.com/app/{APP_ID}/hades/"
CAPSULE = (
    '<!DOCTYPE html><html lang="en"><head>'
    f'<link rel="canonical" href="{FINAL_URL}">'
    f'<meta property="og:url" content="{FINAL_URL}">'
    '</head><body><div class="apphub_AppName">Hades</div>'
    '<div class="game_description_snippet">Short product description.</div>'
    '<div id="game_area_description"><h2>About This Game</h2>'
    "<p>First block.</p><ul><li>Second block.</li></ul></div>"
    "</body></html>"
)


class _Clock:
    def __init__(self) -> None:
        self.monotonic = 100.0

    def now(self) -> float:
        return self.monotonic

    def utc(self) -> datetime:
        return datetime(2026, 8, 7, 12, 0, tzinfo=UTC)


class _Tokens:
    def __init__(self) -> None:
        self.value = 0
        self.sizes: list[int] = []

    def __call__(self, size: int) -> bytes:
        self.sizes.append(size)
        self.value += 1
        return bytes([self.value]) * size


def _coordinator() -> tuple[SteamBrowserHandoffCoordinator, _Clock, _Tokens]:
    clock = _Clock()
    tokens = _Tokens()
    return (
        SteamBrowserHandoffCoordinator(
            monotonic_clock=clock.now,
            utc_clock=clock.utc,
            token_bytes=tokens,
        ),
        clock,
        tokens,
    )


def _submission(
    issue_token: str, pairing_id: str, nonce: str
) -> SteamBrowserSubmission:
    return SteamBrowserSubmission(
        composite=COMPOSITE,
        pairing_id=pairing_id,
        pairing_token=issue_token,
        bridge_nonce=nonce,
        capture_protocol=CAPTURE_PROTOCOL,
        page_url=FINAL_URL,
    )


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
@pytest.mark.parametrize(
    "location",
    [
        f"https://store.steampowered.com/agecheck/app/{APP_ID}/",
        f"/agecheck/app/{APP_ID}/",
    ],
)
def test_exact_same_app_age_gate_redirect_is_the_only_eligible_shape(
    status: int, location: str
) -> None:
    assert (
        classify_steam_store_redirect(status, (location,), APP_ID)
        == "source_age_gate_required"
    )


@pytest.mark.parametrize(
    "status,locations,app_id",
    [
        (300, (f"/agecheck/app/{APP_ID}/",), APP_ID),
        (304, (f"/agecheck/app/{APP_ID}/",), APP_ID),
        (305, (f"/agecheck/app/{APP_ID}/",), APP_ID),
        (306, (f"/agecheck/app/{APP_ID}/",), APP_ID),
        (399, (f"/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (), APP_ID),
        (302, ("",), APP_ID),
        (302, (f"/agecheck/app/{APP_ID}/", f"/agecheck/app/{APP_ID}/"), APP_ID),
        (302, ("/agecheck/app/1145360/é",), APP_ID),
        (302, ("/agecheck/app/1145360/\x1f",), APP_ID),
        (302, ("/" + "a" * 2_048,), APP_ID),
        (302, (f"//store.steampowered.com/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"http://store.steampowered.com/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"https://evil.example/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"https://x.store.steampowered.com/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"https://u@store.steampowered.com/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"https://store.steampowered.com:443/agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"https://store.steampowered.com/agecheck/app/{APP_ID}/?x=1",), APP_ID),
        (302, (f"https://store.steampowered.com/agecheck/app/{APP_ID}/#x",), APP_ID),
        (302, ("https://store.steampowered.com/agecheck/app/%31/",), 1),
        (302, (f"https://store.steampowered.com/agecheck\\app/{APP_ID}/",), APP_ID),
        (302, (f"https://store.steampowered.com//agecheck/app/{APP_ID}/",), APP_ID),
        (302, (f"/agecheck/app/{APP_ID + 1}/",), APP_ID),
        (302, (f"/agecheck/app/{APP_ID}/extra",), APP_ID),
        (302, (f"/agecheck/app/{APP_ID}",), APP_ID),
        (302, (f"/Agecheck/app/{APP_ID}/",), APP_ID),
        (302, ("/agecheck/app/4294967296/",), 4_294_967_295),
        (302, ("/agecheck/app/1/",), 0),
    ],
)
def test_every_other_redirect_shape_remains_rejected(
    status: int, locations: tuple[str, ...], app_id: int
) -> None:
    assert (
        classify_steam_store_redirect(status, locations, app_id)
        == "source_redirect_rejected"
    )


class _RedirectTransport:
    def __init__(self, locations: tuple[str, ...]) -> None:
        self.locations = locations
        self.calls = 0

    async def fetch_product_page(self, steam_app_id: int) -> SteamStoreHttpResponse:
        self.calls += 1
        return SteamStoreHttpResponse(
            status_code=302,
            content_type=None,
            content_encoding=None,
            content_length=None,
            body=b"private redirect body must not exist",
            location_headers=self.locations,
        )


def test_source_maps_only_eligible_redirect_without_follow_parse_or_retry() -> None:
    transport = _RedirectTransport((f"/agecheck/app/{APP_ID}/",))
    service = SteamStoreProductPageService(transport)

    with pytest.raises(SteamStoreProductPageError) as error:
        asyncio.run(service.acquire(APP_ID, "Hades"))

    assert error.value.category == "source_age_gate_required"
    assert error.value.status_code == 409
    assert transport.calls == 1
    assert "private redirect body" not in repr(error.value)


def test_eligibility_and_pairing_are_single_use_bound_and_digest_only() -> None:
    coordinator, clock, tokens = _coordinator()
    coordinator.register_eligibility(COMPOSITE)
    issue = coordinator.begin(COMPOSITE)

    assert tokens.sizes == [16, 32, 16]
    assert len(issue.pairing_id) == 22
    assert len(issue.pairing_token) == 43
    assert len(issue.bridge_nonce) == 22
    assert "=" not in issue.pairing_id + issue.pairing_token + issue.bridge_nonce
    assert base64.urlsafe_b64decode(issue.pairing_id + "==") == bytes([1]) * 16
    assert issue.expires_at == datetime(2026, 8, 7, 12, 10, tzinfo=UTC)
    assert issue.pairing_token not in repr(issue)
    assert issue.pairing_token not in repr(coordinator.__dict__)

    submission = _submission(
        issue.pairing_token,
        issue.pairing_id,
        issue.bridge_nonce,
    )
    coordinator.validate_submission(submission)
    coordinator.consume_submission(submission)
    with pytest.raises(SteamBrowserHandoffError) as replay:
        coordinator.consume_submission(submission)
    assert replay.value.category == "source_browser_handoff_replayed"
    assert issue.pairing_token not in repr(replay.value)

    clock.monotonic += PAIRING_TTL_SECONDS
    with pytest.raises(SteamBrowserHandoffError) as no_longer_known:
        coordinator.validate_submission(submission)
    assert no_longer_known.value.category == "source_browser_handoff_not_eligible"


def test_grant_ttl_replacement_mismatch_and_process_isolation() -> None:
    coordinator, clock, _tokens = _coordinator()
    other, _other_clock, _other_tokens = _coordinator()
    coordinator.register_eligibility(COMPOSITE)
    with pytest.raises(SteamBrowserHandoffError) as isolated:
        other.begin(COMPOSITE)
    assert isolated.value.category == "source_browser_handoff_not_eligible"

    stale = SteamBrowserResearchComposite(
        igdb_id=COMPOSITE.igdb_id,
        selected_title=COMPOSITE.selected_title,
        steam_app_id=COMPOSITE.steam_app_id,
        steam_expected_title=COMPOSITE.steam_expected_title,
        research_object_revision=8,
    )
    with pytest.raises(SteamBrowserHandoffError) as mismatch:
        coordinator.begin(stale)
    assert mismatch.value.category == "source_browser_handoff_stale"

    coordinator.register_eligibility(stale)
    with pytest.raises(SteamBrowserHandoffError) as replaced:
        coordinator.begin(COMPOSITE)
    assert replaced.value.category == "source_browser_handoff_stale"

    clock.monotonic += ELIGIBILITY_TTL_SECONDS
    with pytest.raises(SteamBrowserHandoffError) as expired:
        coordinator.begin(stale)
    assert expired.value.category == "source_browser_handoff_expired"


def test_cancel_is_atomic_and_replay_safe() -> None:
    coordinator, _clock, _tokens = _coordinator()
    coordinator.register_eligibility(COMPOSITE)
    issue = coordinator.begin(COMPOSITE)
    request = SteamBrowserHandoffCancelRequest(
        handoff_stage="cancel",
        **COMPOSITE.__dict__,
        pairing_id=issue.pairing_id,
        pairing_token=issue.pairing_token,
        bridge_nonce=issue.bridge_nonce,
        cancel_reason="user_cancelled",
    )
    coordinator.cancel(request)
    with pytest.raises(SteamBrowserHandoffError) as replay:
        coordinator.cancel(request)
    assert replay.value.category == "source_browser_handoff_replayed"


def test_wrong_token_nonce_composite_and_protocol_fail_safely() -> None:
    coordinator, _clock, _tokens = _coordinator()
    coordinator.register_eligibility(COMPOSITE)
    issue = coordinator.begin(COMPOSITE)
    valid = _submission(issue.pairing_token, issue.pairing_id, issue.bridge_nonce)

    wrong_token = SteamBrowserSubmission(
        **{**valid.__dict__, "pairing_token": "A" * 43}
    )
    with pytest.raises(SteamBrowserHandoffError) as token_error:
        coordinator.validate_submission(wrong_token)
    assert token_error.value.category == "source_browser_handoff_not_eligible"

    for changed in (
        SteamBrowserSubmission(**{**valid.__dict__, "bridge_nonce": "A" * 22}),
        SteamBrowserSubmission(
            **{
                **valid.__dict__,
                "composite": SteamBrowserResearchComposite(
                    **{**COMPOSITE.__dict__, "research_object_revision": 8}
                ),
            }
        ),
    ):
        with pytest.raises(SteamBrowserHandoffError) as stale:
            coordinator.validate_submission(changed)
        assert stale.value.category == "source_browser_handoff_stale"

    for field, value in (
        ("igdb_id", COMPOSITE.igdb_id + 1),
        ("selected_title", "Different game"),
        ("steam_app_id", COMPOSITE.steam_app_id + 1),
        ("steam_expected_title", "Different Steam product"),
    ):
        changed = SteamBrowserSubmission(
            **{
                **valid.__dict__,
                "composite": SteamBrowserResearchComposite(
                    **{**COMPOSITE.__dict__, field: value}
                ),
            }
        )
        with pytest.raises(SteamBrowserHandoffError) as mismatch:
            coordinator.validate_submission(changed)
        assert mismatch.value.category == "source_identity_mismatch"
        assert mismatch.value.field == field


def test_final_product_url_validation_is_exact_and_appid_owned() -> None:
    assert validate_steam_browser_product_page_url(FINAL_URL, APP_ID) == FINAL_URL
    assert (
        validate_steam_browser_product_page_url(
            f"https://store.steampowered.com/app/{APP_ID}/", APP_ID
        )
        == f"https://store.steampowered.com/app/{APP_ID}/"
    )
    for candidate in (
        f"http://store.steampowered.com/app/{APP_ID}/",
        f"https://STORE.steampowered.com/app/{APP_ID}/",
        f"https://store.steampowered.com:443/app/{APP_ID}/",
        f"https://store.steampowered.com/app/{APP_ID}/?x=1",
        f"https://store.steampowered.com/app/{APP_ID}/#x",
        f"https://store.steampowered.com/app/{APP_ID}/bad.slug/",
        f"https://store.steampowered.com/agecheck/app/{APP_ID}/",
        "https://store.steampowered.com/login/",
    ):
        with pytest.raises(SteamBrowserPageError) as error:
            validate_steam_browser_product_page_url(candidate, APP_ID)
        assert error.value.category == "source_browser_handoff_wrong_page"
        assert error.value.field is None

    with pytest.raises(SteamBrowserPageError) as mismatch:
        validate_steam_browser_product_page_url(
            f"https://store.steampowered.com/app/{APP_ID + 1}/", APP_ID
        )
    assert mismatch.value.category == "source_identity_mismatch"
    assert mismatch.value.field == "steam_app_id"


def test_capsule_allowlist_preserves_parser_authority() -> None:
    validated = validate_steam_store_browser_capsule(CAPSULE)
    projection = project_steam_store_html(
        validated,
        steam_app_id=APP_ID,
        expected_title="Hades",
        retrieved_at=datetime(2026, 8, 7, tzinfo=UTC),
    )
    assert projection.validated_title == "Hades"
    assert projection.short_description == "Short product description."
    assert projection.about_text == "First block.\nSecond block."


@pytest.mark.parametrize(
    "hostile",
    [
        "<script>alert(1)</script>",
        "<style>x</style>",
        "<form></form>",
        "<input>",
        "<button>x</button>",
        "<iframe></iframe>",
        "<img src=x>",
        "<!--comment-->",
    ],
)
def test_capsule_forbidden_content_fails_before_semantic_parser(hostile: str) -> None:
    candidate = CAPSULE.replace("</body>", hostile + "</body>")
    with pytest.raises(SteamBrowserPageError) as error:
        validate_steam_store_browser_capsule(candidate)
    assert error.value.category == "source_structure_changed"


def test_capsule_rejects_attributes_roots_overflow_and_parser_mismatch() -> None:
    hostile_candidates = (
        CAPSULE.replace("<p>", '<p onclick="x">'),
        CAPSULE + CAPSULE,
        CAPSULE.replace('<html lang="en">', '<html lang="fr">'),
        CAPSULE.replace(FINAL_URL, f"https://store.steampowered.com/app/{APP_ID + 1}/"),
    )
    validate_steam_store_browser_capsule(hostile_candidates[2])
    for candidate in hostile_candidates[:2]:
        with pytest.raises(SteamBrowserPageError):
            validate_steam_store_browser_capsule(candidate)
    with pytest.raises(SteamStoreHtmlProjectionError):
        project_steam_store_html(
            hostile_candidates[2],
            steam_app_id=APP_ID,
            expected_title="Hades",
            retrieved_at=datetime(2026, 8, 7, tzinfo=UTC),
        )
    identity_capsule = validate_steam_store_browser_capsule(hostile_candidates[3])
    with pytest.raises(SteamStoreHtmlProjectionError) as identity:
        project_steam_store_html(
            identity_capsule,
            steam_app_id=APP_ID,
            expected_title="Hades",
            retrieved_at=datetime(2026, 8, 7, tzinfo=UTC),
        )
    assert identity.value.category == "source_identity_mismatch"

    with pytest.raises(SteamBrowserPageError) as too_large:
        validate_steam_store_browser_capsule("x" * 32_769)
    assert too_large.value.category == "source_response_too_large"


def test_submit_request_repr_never_contains_token_or_capsule() -> None:
    request = SteamBrowserHandoffSubmitRequest(
        handoff_stage="submit",
        **COMPOSITE.__dict__,
        pairing_id="A" * 22,
        pairing_token="B" * 43,
        bridge_nonce="C" * 22,
        capture_method=CAPTURE_METHOD,
        capture_protocol=CAPTURE_PROTOCOL,
        page_url=FINAL_URL,
        page_html=CAPSULE,
    )
    rendered = repr(request)
    assert "B" * 43 not in rendered
    assert CAPSULE not in rendered
