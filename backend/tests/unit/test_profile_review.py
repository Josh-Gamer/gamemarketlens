"""Private profile inspection. The SC131 release channel is simulated here."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock, call
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_direct_research_models import (
    ResearchEnvelope,
    encode_envelope,
)
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_identity_session import IdentityDiscoverySession
from game_market_intel.api.bff_profile_models import ProfileRequest, ProfileReview
from game_market_intel.api.bff_profile_review import review_profile
from game_market_intel.api.bff_provider_query import GameRead, Projection
from game_market_intel.api.bff_provider_window import Discovery
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    ResearchTrialWindow,
)
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.search_catalog import CONTRACT as PREVIOUS

if TYPE_CHECKING:
    import test_joint_game_evidence as joint
    import test_provider_product as products
    import test_provider_window as windows
else:
    from tests.unit import test_joint_game_evidence as joint
    from tests.unit import test_provider_product as products
    from tests.unit import test_provider_window as windows

BODY = {
    "action": "review_profile",
    "igdb_id": 1950,
    "selected_title": "Clockwork Orchard",
}
PC = "PC (Microsoft Windows)"
PAST = 1_600_000_000
REFUSED = (JointStop, IdentityServiceError, SessionAuthorizationRequired, Unconfirmed)


@pytest.mark.parametrize(
    "invalid",
    [
        {"igdb_id": True},
        {"igdb_id": "1950"},
        {"igdb_id": 0},
        {"selected_title": ""},
        {"purpose": "identity"},
        {"profile_target": "d" * 64},
        {"permit": str(uuid4())},
        {"action": "review_purchase"},
    ],
)
def test_reject_malformed_or_privileged_fields(invalid: dict[str, object]) -> None:
    with pytest.raises(RejectedRequest):
        validate_json_body(json.dumps(BODY | invalid).encode(), "prepare_trial")


class Lane:
    """Real parent session, fake admission, no reachable outbound transports."""

    def __init__(self) -> None:
        self.at = datetime.now(UTC)
        item = products.draw("profile")
        self.owner = item.owner
        self.login: BusinessSessionAuthorization | None = BusinessSessionAuthorization(
            item.owner, uuid4(), bytes(32), item.until
        )
        self.admission = Mock()
        self.admission.discovery.side_effect = [
            {"outcome": "admitted"},
            {"outcome": "completed"},
        ]
        config = ResearchTrialConfiguration(
            trial_id=item.trial,
            owner_user_id=item.owner,
            version="private-research-v2",
        )
        self.admission.window.return_value = ResearchTrialWindow(
            **config.model_dump(),
            starts_at=self.at - timedelta(minutes=1),
            ends_at=self.at + timedelta(days=1, minutes=-1),
            retention_until=None,
        )
        use = TrialSourceUse.model_validate(
            joint.scope(at=self.at)
            .use_versions[0]
            .model_dump(exclude={"retention_until"})
        )
        self.admission.permissions.return_value = TrialPermissions(
            outcome="available",
            use_versions=(use,),
            retention_until=None,
            providers=("igdb",),
        )
        self.channel = Mock(spec=Discovery, choice_relay=None)
        self.channel.controller = Mock(trial=item.trial, contract=CONTRACT)
        self.channel.active = Mock(return_value=True)
        self.channel.window = windows.scope().model_copy(
            update={
                "purpose": "product",
                "identities": (),
                "uses": ("profile",),
                "starts": self.at - timedelta(seconds=10),
                "ends": item.until,
            }
        )
        self.channel.read.side_effect = self.read
        self.raw = Mock()
        self.resolver = Mock()
        self.parent = TrialIdentityTransport(
            self.admission, item.owner, self.raw, isolate_provider_failures=True
        )
        self.runtime = Mock(spec=BffTrialResearch, saved_release=None)
        self.runtime.admission = self.admission
        self.runtime.client = Mock()
        self.runtime.configuration = config
        self.runtime.source_gate = Mock(scheduled=True)
        self.runtime.resources = Mock(configured_streams=("igdb",))
        self.runtime.reviewed_search = self.channel
        self.runtime.clock = lambda: self.at
        self.runtime.identity.return_value = IdentityDiscoverySession(
            self.parent, self.resolver
        )
        self.row: dict[str, object] = {
            "id": item.game,
            "name": BODY["selected_title"],
            "url": "https://www.igdb.com/games/synthetic",
            "game_type": {"type": "Main Game"},
            "game_status": {"status": "Released"},
            "platforms": [{"name": PC}],
            "first_release_date": PAST,
            "summary": "SYNTHETIC-PROJECTION-ONLY",
            "release_dates": [
                {
                    "date": PAST,
                    "platform": {"name": PC},
                    "status": {"name": "Full Release"},
                }
            ],
        }

    def read(
        self, query: GameRead, session: UUID, permitted: Callable[[GameRead], bool]
    ) -> Projection:
        assert self.login and self.login.session == session
        assert query.purpose == "profile" and query.slot == 0
        assert query.owner == self.owner and query.parent == self.parent.operation
        assert query.trial == self.runtime.configuration.trial_id
        assert query.game == query.target == 1950
        assert query.cap == 262_144 and query.until <= self.login.admission_deadline
        assert permitted(query) and not permitted(query.model_copy(update={"game": 7}))
        body = json.dumps([self.row]).encode()
        reply = IdentityHttpResponse(200, "application/json", str(len(body)), body)
        return query.project(reply, self.at)

    def run(self, *, dispatch: bool = False) -> ProfileReview:
        async def check() -> ProfileReview:
            request = validate_json_body(json.dumps(BODY).encode(), "prepare_trial")
            assert isinstance(request, ProfileRequest)
            if dispatch:
                outer = Mock(spec=BffDirectResearchRuntime)
                outer._trial = self.runtime
                result = await BffDirectResearchRuntime._prepare_trial_owned(
                    outer, self.owner, request
                )
                assert isinstance(result, ProfileReview)
                return result
            return await review_profile(
                self.runtime,
                self.owner,
                request,
                source_deadline=asyncio.get_running_loop().time() + 15,
            )

        with authorization_scope(self.login):
            return asyncio.run(check())

    def closed(self) -> None:
        self.channel.read.assert_called_once()
        assert self.admission.discovery.call_args_list == [
            call(self.owner, self.parent.operation, "begin"),
            call(self.owner, self.parent.operation, "close", failed=False),
        ]
        assert self.raw.mock_calls == self.resolver.mock_calls == []
        self.runtime.prepare.assert_not_called()
        assert not self.runtime.client.mock_calls
        assert {c[0] for c in self.admission.mock_calls} == {
            "window",
            "permissions",
            "discovery",
        }


def test_review_profile_uses_only_the_admitted_profile_parent() -> None:
    lane = Lane()
    result = lane.run(dispatch=True)
    lane.closed()
    assert result.windows_dates == (PAST,)
    data = json.loads(encode_envelope(ResearchEnvelope(data=result), 4096))["data"]
    assert data == {
        "action": "review_profile",
        "truncated": False,
        "igdb_id": 1950,
        "title": "Clockwork Orchard",
        "game_status": "Released",
        "game_type": "Main Game",
        "windows_dates": [PAST],
        "has_past_windows_full_release_row": True,
        "has_parent_or_version": False,
        "release_assessment": {
            "version": "windows-release-v1",
            "verdict": "supported",
            "source": "igdb",
            "kind": "Main Game",
            "overall": "Released",
            "checked": 1,
            "retained": 1,
            "coverage": "complete",
            "windows_full": 1,
            "conflicts": 0,
        },
        "requests": 4,
    }
    del data["release_assessment"]
    legacy = ProfileReview.model_validate_json(json.dumps(data))
    assert legacy.model_dump(mode="json") == data
    data["windows_dates"] = [PAST] * 13
    with pytest.raises(ValueError, match="Legacy review"):
        ProfileReview.model_validate_json(json.dumps(data))


@pytest.mark.parametrize(
    "release",
    [
        {"date": PAST, "platform": {"name": PC}},
        {"date": PAST, "platform": {"name": PC}, "status": {"name": "Early Access"}},
        {
            "date": PAST,
            "platform": {"name": "Linux"},
            "status": {"name": "Full Release"},
        },
        {"platform": {"name": PC}, "status": {"name": "Full Release"}},
        {
            "date": 4_102_444_800,
            "platform": {"name": PC},
            "status": {"name": "Full Release"},
        },
    ],
)
def test_date_or_global_status_cannot_prove_windows_release(
    release: dict[str, object],
) -> None:
    lane = Lane()
    lane.row["release_dates"] = [release]
    result = lane.run()
    assert not result.has_past_windows_full_release_row
    if release["platform"] != {"name": PC} or "date" not in release:
        assert not result.windows_dates
    lane.closed()


def test_row_evidence_does_not_override_global_status_or_version() -> None:
    lane = Lane()
    lane.row.update(
        game_type={"type": "DLC"},
        game_status={"status": "Early Access"},
        parent_game={"id": 6, "name": "Synthetic Parent"},
    )
    response = lane.run()
    assert response.game_status == "Early Access" and response.game_type == "DLC"
    assert response.has_past_windows_full_release_row
    assert response.has_parent_or_version
    assert "full_release" not in response.model_dump()
    lane.closed()


@pytest.mark.parametrize("count", [12, 13, 32])
def test_review_reports_every_retained_windows_date(count: int) -> None:
    lane = Lane()
    lane.row["release_dates"] = [
        {"date": PAST + index, "platform": {"name": PC}} for index in range(count)
    ]
    response = lane.run()
    assert not response.truncated
    assert response.windows_dates == tuple(PAST + index for index in range(count))
    assert not response.has_past_windows_full_release_row
    assert response.release_assessment is not None
    assert response.release_assessment.verdict == "insufficient"
    assert response.release_assessment.checked == count
    lane.closed()


def test_review_reports_truncated_release_evidence() -> None:
    lane = Lane()
    # The size budget, rather than a blanket 12-row cutoff, now requires omission.
    lane.row["summary"] = "x" * 1150
    lane.row["release_dates"] = [
        {
            "date": PAST + index,
            "platform": {"name": PC},
            "release_region": {"region": "R" * 200},
            "human": "H" * 200,
        }
        for index in range(13)
    ]
    response = lane.run()
    assert response.truncated and len(response.windows_dates) == 12
    assert not response.has_past_windows_full_release_row
    assert response.release_assessment is not None
    assert response.release_assessment.checked == 13
    assert response.release_assessment.retained == 12
    assert response.release_assessment.coverage == "limited"
    lane.closed()


@pytest.mark.parametrize("conflict", [False, True])
def test_review_checks_tail_before_omitting_other_platforms(conflict: bool) -> None:
    lane = Lane()
    del lane.row["game_status"]
    rows: list[dict[str, object]] = [
        {"platform": {"name": "Linux"}, "date": PAST + i, "human": "H" * 200}
        for i in range(32)
    ]
    rows[12] = {
        "date": PAST + 12,
        "platform": {"name": PC},
        "status": {"name": "Full Release"},
    }
    if conflict:
        rows[31] = {
            "date": PAST + 31,
            "platform": {"name": PC},
            "status": {"name": "Early Access"},
        }
    lane.row["release_dates"] = rows
    response = lane.run()
    assert response.truncated and response.game_status is None
    assert response.has_past_windows_full_release_row
    expected = (PAST + 12, PAST + 31) if conflict else (PAST + 12,)
    assert response.windows_dates == expected
    result = response.release_assessment
    assert result is not None and result.checked == 32 and result.retained < 32
    assert result.verdict == ("conflict" if conflict else "supported")
    assert result.conflicts == int(conflict)
    assert result.windows_full == 1
    lane.closed()


@pytest.mark.parametrize(
    "cause",
    [
        "no_login",
        "other_login",
        "closed",
        "expired",
        "wrong_trial",
        "missing_use",
        "wrong_provider",
        "missing_display",
        "not_configured",
        "unscheduled",
        "prior_contract",
        "identity_only",
        "missing_channel",
        "wrong_target_commitment",
    ],
)
def test_permission_refusal_makes_no_provider_draw(cause: str) -> None:
    lane = Lane()
    window = lane.admission.window.return_value
    rights = lane.admission.permissions.return_value
    channel = lane.channel
    if cause == "no_login":
        lane.login = None
    elif cause == "other_login":
        lane.login = BusinessSessionAuthorization(
            uuid4(), uuid4(), bytes(32), window.ends_at
        )
    elif cause == "closed":
        lane.admission.window.return_value = window.model_copy(update={"closed": True})
    elif cause == "expired":
        lane.admission.window.return_value = window.model_copy(
            update={"ends_at": lane.at - timedelta(seconds=1)}
        )
    elif cause == "wrong_trial":
        channel.controller.trial = uuid4()
    elif cause == "missing_use":
        lane.admission.permissions.return_value = rights.model_copy(
            update={"use_versions": ()}
        )
    elif cause == "wrong_provider":
        lane.admission.permissions.return_value = rights.model_copy(
            update={"providers": ("steam",)}
        )
    elif cause == "missing_display":
        use = rights.use_versions[0].model_copy(update={"display": False})
        lane.admission.permissions.return_value = rights.model_copy(
            update={"use_versions": (use,)}
        )
    elif cause == "not_configured":
        lane.runtime.resources.configured_streams = ()
    elif cause == "unscheduled":
        lane.runtime.source_gate.scheduled = False
    elif cause == "prior_contract":
        channel.controller.contract = PREVIOUS
    elif cause == "identity_only":
        channel.window = channel.window.model_copy(update={"uses": ("identity",)})
    elif cause == "missing_channel":
        lane.runtime.reviewed_search = None
    else:
        assert cause == "wrong_target_commitment"
        channel.window = channel.window.model_copy(update={"profile_target": "d" * 64})

    with pytest.raises(REFUSED):
        lane.run()
    channel.read.assert_not_called()
    lane.runtime.prepare.assert_not_called()
    assert lane.raw.mock_calls == lane.resolver.mock_calls == []


@pytest.mark.parametrize("prefix", [0, 31])
@pytest.mark.parametrize(
    "field,value",
    [("status", "Full Release "), ("platform", PC + " ")],
)
def test_normalized_labels_cannot_create_exact_release_evidence(
    field: str, value: str, prefix: int
) -> None:
    lane = Lane()
    row = {
        "date": PAST,
        "platform": {"name": PC},
        "status": {"name": "Full Release"},
    }
    row[field] = {"name": value}
    lane.row["release_dates"] = [
        *[
            {"date": PAST, "platform": {"name": PC}, "human": "H" * 200}
            for _ in range(prefix)
        ],
        row,
    ]
    with pytest.raises(IdentityServiceError):
        lane.run()
    lane.channel.read.assert_called_once()


@pytest.mark.parametrize("cause", ["wrong_id", "wrong_title", "lost_confirmation"])
def test_rejected_reply_does_not_repeat_the_turn(cause: str) -> None:
    lane = Lane()
    if cause == "wrong_id":
        lane.row["id"] = 1951
    elif cause == "wrong_title":
        lane.row["name"] = "Clockwork Orchard Expansion"
    else:
        lane.channel.read.side_effect = Unconfirmed()
    with pytest.raises(REFUSED):
        lane.run()
    lane.channel.read.assert_called_once()
    assert [c.args[2] for c in lane.admission.discovery.call_args_list] == [
        "begin",
        "close",
    ]
    assert not lane.raw.mock_calls and not lane.resolver.mock_calls
    lane.runtime.prepare.assert_not_called()
