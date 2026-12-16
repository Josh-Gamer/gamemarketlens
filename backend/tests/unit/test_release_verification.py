"""Only a reviewed official mapping and separately metered extract may qualify."""

import asyncio
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import httpx
import pytest

from game_market_intel.identity.platform_release import ReleaseAssessment, assess_igdb
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.services.release_verification import (
    Purpose,
    ReleaseReview,
    ReleaseScope,
    SavedRelease,
    supplement,
    verified_profile,
)

if TYPE_CHECKING:
    from test_official_web_binding import binding
    from test_official_web_collection import Probe
    from test_official_web_projection import NOW, discovery
else:
    from tests.unit.test_official_web_binding import binding
    from tests.unit.test_official_web_collection import Probe
    from tests.unit.test_official_web_projection import NOW, discovery

TEXT = "Example Game for Windows is now officially released."
MISSING = assess_igdb({"game_type": {"type": "Main Game"}}, NOW.timestamp(), retained=0)


class Check:
    def __init__(self, purpose: Purpose = "profile") -> None:
        request = discovery().extraction((0,))
        plan = binding(request)
        self.probe = Probe(plan)
        self.probe.body = {
            "results": [{"url": request.pages[0].url, "raw_content": TEXT}],
            "failed_results": [],
            "usage": {"credits": 0},
        }
        self.at = NOW
        self.reads = 0
        self.scope = ReleaseScope(
            owner=plan.owner_user_id,
            study=uuid4(),
            sample=uuid4(),
            approval="c" * 64,
            purpose=purpose,
            igdb=50,
            steam=100,
            title=request.search.scope.game_title,
            identity=request.search.scope.identity_sha256,
            closes=plan.deadline_at,
        )
        self.notice = ReleaseNotice(
            version="official-windows-release-v1",
            subject=self.scope.subject,
            receipt="d" * 64,
            issuer="developer",
            verification_count=1,
            edition="main-game",
            platform="Windows",
            status="full-release",
            released=NOW.date() - timedelta(days=2),
            checked=NOW,
            expires=NOW + timedelta(hours=1),
        )
        self.review = ReleaseReview(
            version="official-release-check-v1",
            scope=self.scope,
            binding=plan.sha256,
            content=sha256(TEXT.encode()).hexdigest(),
            notice=self.notice,
            synthetic=True,
            maximum_nano=100,
        )
        self.active: str | None = self.review.key

    def read(self) -> OfficialWebCollectionRecord:
        self.reads += 1
        return OfficialWebCollectionRecord.model_validate_json(
            self.probe.journal.model_dump_json()
        )

    def run(self, assessment: ReleaseAssessment = MISSING) -> ReleaseNotice | None:
        return asyncio.run(
            supplement(
                assessment,
                self.scope,
                self.review,
                approved=lambda: self.active,
                accounting=self.probe,
                readback=self.read,
                turns=self.probe,
                api_key=self.probe.key,
                clock=lambda: self.at,
                transport=httpx.MockTransport(self.probe.handle),
            )
        )


@pytest.mark.parametrize("purpose", ["profile", "identity", "comparison", "experiment"])
def test_separate_permission_and_readback_without_replay(purpose: Purpose) -> None:
    check = Check(purpose)
    verified = check.run()
    assert verified and verified.page and verified.page.review == check.review.key
    assert verified.page.synthetic and verified.page.igdb == check.scope.igdb
    assert verified.model_copy(update={"page": None}) == check.notice
    read = check.read()
    assert read.state == "finished" and read.held_usd_nano == 100 and read.money is None
    assert check.run() == verified
    assert (
        check.probe.events.count("http") == 1 and check.probe.events.count("key") == 1
    )
    scope = check.scope
    if purpose == "experiment":
        target = Target(
            version="paired-target-v1",
            sample=scope.sample,
            title=scope.title,
            steam=scope.steam,
        )
        prepared = check.review.prepare_target(target, read, NOW, check.active)
        assert target.key != prepared.key and prepared.notice == verified
        with pytest.raises(ValueError, match="license expires"):
            prepared.check_notice(
                scope.owner,
                scope.study,
                scope.approval,
                NOW,
                NOW + timedelta(minutes=2),
            )
        prepared.check_notice(
            scope.owner, scope.study, scope.approval, NOW, scope.closes
        )
        with pytest.raises(PermissionError):
            check.review.prepare_target(prepared, read, NOW, check.active)
    else:
        exact = verified_profile(
            MISSING, None, check.review, scope, read, NOW, check.active
        )
        assert (exact.source, exact.verdict, exact.overall) == (
            "official",
            "supported",
            None,
        )
        assert MISSING.source == "none" and MISSING.verdict == "insufficient"
        conflict = verified_profile(
            MISSING, int(NOW.timestamp()), check.review, scope, read, NOW, check.active
        )
        assert conflict.verdict == "conflict"
    check.active = None
    with pytest.raises(PermissionError):
        check.run()
    assert check.probe.events.count("http") == 1


def test_refuse_changed_page_and_synthetic_into_live_review() -> None:
    check = Check()
    check.review = check.review.model_copy(update={"content": "f" * 64})
    check.active = check.review.key
    assert check.run() is None
    assert check.run() is None
    assert check.probe.events.count("http") == 1

    def denied() -> OfficialWebCollectionRecord:
        raise AssertionError("No live supplemental read")

    saved = SavedRelease(check.review, lambda: check.active, denied)
    scope = check.scope
    assert (
        saved.profile(
            scope.owner,
            scope.study,
            scope.igdb,
            scope.title,
            None,
            MISSING,
            lambda: NOW,
        )
        == MISSING
    )


@pytest.mark.parametrize(
    "reason",
    [
        "changed",
        "revoked",
        "budget",
        "expired",
        "cross",
        "execution",
        "different-issuer",
    ],
)
def test_refusal_before_key_and_transport(reason: str) -> None:
    check = Check()
    if reason == "changed":
        check.scope = check.scope.model_copy(update={"steam": 123})
    if reason == "revoked":
        check.active = None
    if reason == "budget":
        check.review = check.review.model_copy(update={"maximum_nano": 99})
        check.active = check.review.key
    if reason == "expired":
        check.at = check.scope.closes
    if reason == "cross":
        check.scope = check.scope.model_copy(update={"owner": uuid4()})
    if reason == "execution":
        check.probe.revoke_after_queue = True
    if reason == "different-issuer":
        check.review = check.review.model_copy(
            update={"notice": check.notice.model_copy(update={"issuer": "publisher"})}
        )
    with pytest.raises((PermissionError, ValueError)):
        check.run()
    assert "key" not in check.probe.events
    assert "http" not in check.probe.events
    if reason in ("changed", "revoked", "expired", "cross"):
        assert check.reads == 0


def test_lost_acknowledgement_does_not_reissue_or_refund() -> None:
    check = Check()
    check.probe.error_at = "project"
    with pytest.raises(RuntimeError, match="lost acknowledgement"):
        check.run()
    assert check.read().state == "returned"
    with pytest.raises(PermissionError):
        check.run()
    assert check.probe.events.count("http") == 1 and check.read().held_usd_nano == 100


@pytest.mark.parametrize("failure", [TimeoutError, PermissionError, ValueError])
def test_optional_read_failure_preserves_the_completed_profile(
    failure: type[Exception], caplog: pytest.LogCaptureFixture
) -> None:
    check = Check()
    scope = check.scope
    review = check.review.model_copy(update={"synthetic": False})

    def unavailable() -> OfficialWebCollectionRecord:
        raise failure("restricted diagnostic")

    saved = SavedRelease(review, lambda: review.key, unavailable)
    assert (
        saved.profile(
            scope.owner,
            scope.study,
            scope.igdb,
            scope.title,
            None,
            MISSING,
            lambda: NOW,
        )
        == MISSING
    )
    assert "Release evidence" in caplog.text
    assert "restricted diagnostic" not in caplog.text


def test_official_release_does_not_cross_store_ids() -> None:
    check = Check("experiment")
    approved = check.run()
    assert approved is not None and approved.page is not None
    wrong = check.scope.model_copy(update={"igdb": check.scope.igdb + 1})
    with pytest.raises(PermissionError):
        check.review.saved(wrong, check.read(), NOW, check.active)


def test_no_supplement_when_final_or_conflicting() -> None:
    # Both positive and conflicting evidence avoid an additional request.
    check = Check()
    for status in ("Early Access", "Full Release"):
        assessment = assess_igdb(
            {
                "game_type": {"type": "Main Game"},
                "release_dates": [
                    {
                        "platform": {"name": "PC (Microsoft Windows)"},
                        "date": int(NOW.timestamp()),
                        "status": {"name": status},
                    }
                ],
            },
            NOW.timestamp(),
            retained=1,
        )
        assert check.run(assessment) is None
    assert not check.probe.events
