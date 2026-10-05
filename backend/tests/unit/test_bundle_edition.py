"""A missing edition AppID never becomes a fabricated app or another game."""

from __future__ import annotations

import copy
import json
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.api.bff_bundle_edition_identity import (
    BundleEditionIdentityAdapter,
)
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.identity.igdb import project_igdb_candidates
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.trial_policy import TrialSelectionUnsupported
from game_market_intel.sources.igdb_bundle_profile import split_bundle_profile
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter
from game_market_intel.sources.joint_request_boundary import request_boundary
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_edition_base as edition
    import test_edition_base_report as report
    import test_private_source_failures as service
else:
    from tests.unit import test_edition_base as edition
    from tests.unit import test_edition_base_report as report
    from tests.unit import test_private_source_failures as service


def identity_rows() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    row = edition.identity_row()
    parent = row.pop("version_parent")
    row.pop("version_title")
    row["game_type"] = {"type": "Bundle"}
    parent["bundles"] = [200]
    return row, [parent]


def adapter() -> BundleEditionIdentityAdapter:
    selected, _ = identity_rows()
    candidate = project_igdb_candidates(
        [selected],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
        evaluation_instant=edition.NOW.timestamp(),
    )[0]
    return BundleEditionIdentityAdapter(candidate)


def proof() -> EditionBase:
    value = adapter()
    value.project_candidates(
        identity_rows()[1],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
        evaluation_instant=edition.NOW.timestamp(),
    )
    assert value.edition_base is not None
    return value.edition_base


def profile_rows() -> list[dict[str, Any]]:
    selected = edition.profile_row()
    parent = selected.pop("version_parent")
    selected.pop("version_title")
    selected["game_type"] = {"type": "Bundle"}
    parent["bundles"] = [200]
    return [selected, parent]


def test_reverse_base_keeps_selected_bundle_and_has_no_purchase_identity() -> None:
    value = adapter()
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200)
    rows = identity_rows()[1]
    before = copy.deepcopy(rows)
    candidates = value.project_candidates(
        rows, request, evaluation_instant=edition.NOW.timestamp()
    )
    assert rows == before and candidates[0].source_game_id == 100
    assert value.selected.source_game_id == 200 and not value.selected.external_ids
    assert value.base_candidate and value.base_candidate.external_ids[0].uid == "123456"
    assert proof().matches_selected(value.selected)
    assert proof().evidence_references == (
        "igdb:200/bundle_base:100",
        "igdb:100/bundles:200",
    )
    assert "where bundles = (200); limit 6;" in value.build_query(request)
    assert "bundle_members" not in edition.proof().model_dump()


@pytest.mark.parametrize(
    "case",
    [
        "empty",
        "overflow",
        "duplicate",
        "two_games",
        "foreign_addon",
        "unknown_type",
        "wrong_bundle",
        "bool_id",
        "nested",
        "bad_slug",
    ],
)
def test_missing_ambiguous_or_foreign_reverse_members_are_rejected(case: str) -> None:
    rows = identity_rows()[1]
    if case == "empty":
        rows = []
    elif case == "overflow":
        rows *= 6
    elif case == "duplicate":
        rows *= 2
    elif case == "two_games":
        rows.append({**rows[0], "id": 101, "name": "Other game"})
    elif case == "foreign_addon":
        rows.append(
            {
                "id": 101,
                "name": "Other add-on",
                "slug": "other-addon",
                "game_type": {"type": "DLC Addon"},
                "bundles": [200],
                "parent_game": {"id": 999, "name": "Other game"},
            }
        )
    elif case == "unknown_type":
        rows[0]["game_type"] = {"type": "Game"}
    elif case == "wrong_bundle":
        rows[0]["bundles"] = [201]
    elif case == "bool_id":
        rows[0]["id"] = True
    elif case == "nested":
        rows[0]["version_parent"] = {"id": 999, "name": "Other"}
    else:
        rows[0]["slug"] = "invalid/slug"
    value = adapter()
    with pytest.raises(TrialSelectionUnsupported):
        value.project_candidates(
            rows,
            IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
            evaluation_instant=edition.NOW.timestamp(),
        )
    assert value.edition_base is None and value.base_candidate is None


@pytest.mark.parametrize("kind", ["Pack", "Pack / Addon"])
@pytest.mark.parametrize("parent_id", [100, 999, None])
def test_cosmetic_pack_requires_its_recorded_base(
    kind: str, parent_id: int | None
) -> None:
    rows = identity_rows()[1]
    pack: dict[str, Any] = {
        "id": 101,
        "name": "Seasonal Skins",
        "slug": "seasonal-skins",
        "game_type": {"type": kind},
        "bundles": [200],
    }
    if parent_id is not None:
        pack["parent_game"] = {"id": parent_id, "name": "Clockwork Orchard"}
    rows.append(pack)
    value = adapter()
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200)
    if parent_id != 100:
        with pytest.raises(TrialSelectionUnsupported):
            value.project_candidates(
                rows, request, evaluation_instant=edition.NOW.timestamp()
            )
        assert value.edition_base is None
        return
    value.project_candidates(rows, request, evaluation_instant=edition.NOW.timestamp())
    assert value.edition_base is not None and value.edition_base.igdb_id == 100
    assert value.edition_base.bundle_members[1].game_type == kind.casefold()
    assert (
        EditionBase.model_validate_json(value.edition_base.model_dump_json())
        == value.edition_base
    )
    profiles = profile_rows()
    profiles.append(pack)
    selected, base = split_bundle_profile(
        profiles, 200, value.edition_base, retrieved_at=edition.NOW
    )
    assert selected[0]["id"] == 200 and base.source_game_id == 100


@pytest.mark.parametrize(
    "stage", ["membership", "candidate_projection", "edition_proof"]
)
def test_bundle_failure_has_finite_diagnostics_without_source_values(
    stage: str,
) -> None:
    rows = identity_rows()[1]
    rows[0]["name"] = "PRIVATE_TITLE"
    value = adapter()
    if stage == "membership":
        rows[0]["game_type"] = {"type": "PRIVATE_TYPE"}
    elif stage == "candidate_projection":
        rows[0]["PRIVATE_FIELD"] = "PRIVATE_VALUE"
    else:
        context = value.selected.version_or_parent_context.model_copy(
            update={"version_title": "PRIVATE_VERSION"}
        )
        value.selected = value.selected.model_copy(
            update={"version_or_parent_context": context}
        )
    receipts: list[str] = []
    value.diagnose = BffResearchObservation(receipts.append).bundle_edition_failure
    with pytest.raises(TrialSelectionUnsupported) as error:
        value.project_candidates(
            rows,
            IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
            evaluation_instant=edition.NOW.timestamp(),
        )
    assert error.value.check == "game_type" and len(receipts) == 1
    record = json.loads(receipts[0])
    assert record["event"] == "bundle_edition_failure" and record["stage"] == stage
    assert record["member_types"] == [
        "unrecognized" if stage == "membership" else "main game"
    ]
    assert "PRIVATE" not in receipts[0] and value.edition_base is None


def admission() -> service.Admission:
    value = report.admission()
    value.scope = JointScope.model_validate(
        value.scope.model_dump() | {"edition_base": proof()}
    )
    return value


class Fixtures(JointFixtures):
    rows: list[dict[str, Any]] | None = None

    def transport(self, stream: Stream) -> httpx.MockTransport:
        inner = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if stream == "igdb" and request.url.host == "api.igdb.com":
                assert b"where id = 200 | bundles = (200);" in request.content
                assert b"limit 7;" in request.content
                return httpx.Response(
                    200, json=self.rows if self.rows is not None else profile_rows()
                )
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)


def generated() -> JointReportExport:
    result, settled, model = service.run(Fixtures(), admission())
    assert isinstance(result, JointReportExport)
    assert len(model.calls) == 2 and settled.actions[-1] == "close"
    return result


def test_bundle_originals_save_reopen_and_do_not_invent_version_parent() -> None:
    result = generated()
    assert result.igdb_projection and result.igdb_projection.game_type == "Bundle"
    assert result.igdb_projection.version_parent is None
    assert result.edition_base_projection
    assert result.edition_base_projection.source_game_id == 100
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    scope = result.descriptor.scope
    query = JointIgdbIdentityAdapter(scope).build_query(200)
    request = httpx.Request("POST", "https://api.igdb.com/v4/games", content=query)
    assert request_boundary("igdb", scope, request) == ("games", 262144)
    widened = httpx.Request(
        "POST", request.url, content=query.replace("limit 7;", "limit 8;")
    )
    with pytest.raises(JointStop):
        request_boundary("igdb", scope, widened)


@pytest.mark.parametrize(
    "case", ["lost_member", "new_member", "duplicate", "changed_base"]
)
def test_collection_rechecks_the_prepared_relationship(case: str) -> None:
    rows = profile_rows()
    if case == "lost_member":
        rows.pop()
    elif case == "new_member":
        rows.append({**rows[1], "id": 101})
    elif case == "duplicate":
        rows.append(rows[1])
    else:
        rows[1]["name"] = "Other game"
    with pytest.raises(IgdbGameProfileProjectionError):
        split_bundle_profile(rows, 200, proof(), retrieved_at=edition.NOW)


@pytest.mark.parametrize(
    "case",
    ["matching", "untitled", "foreign_id", "foreign_name", "title_only", "parent"],
)
def test_bundle_version_edge_must_agree_with_reverse_members(case: str) -> None:
    selected, members = identity_rows()
    selected["version_parent"] = {"id": 100, "name": "Clockwork Orchard"}
    selected["version_title"] = "Deluxe Edition"
    if case == "untitled":
        selected.pop("version_title")
    elif case == "foreign_id":
        selected["version_parent"]["id"] = 999
    elif case == "foreign_name":
        selected["version_parent"]["name"] = "Other game"
    elif case == "title_only":
        selected.pop("version_parent")
    elif case == "parent":
        selected["parent_game"] = {"id": 100, "name": "Clockwork Orchard"}
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200)
    candidate = project_igdb_candidates(
        [selected], request, evaluation_instant=edition.NOW.timestamp()
    )[0]
    value = BundleEditionIdentityAdapter(candidate)
    if case not in {"matching", "untitled"}:
        with pytest.raises(TrialSelectionUnsupported):
            value.project_candidates(
                members, request, evaluation_instant=edition.NOW.timestamp()
            )
        return
    value.project_candidates(
        members, request, evaluation_instant=edition.NOW.timestamp()
    )
    assert value.edition_base == proof()
    assert value.edition_base.matches_selected(candidate)


def test_consistent_bundle_version_survives_collection_save_and_readback() -> None:
    fixtures = Fixtures()
    fixtures.rows = profile_rows()
    fixtures.rows[0]["version_parent"] = {"id": 100, "name": "Clockwork Orchard"}
    fixtures.rows[0]["version_title"] = "Deluxe Edition"
    result, settled, model = service.run(fixtures, admission())
    assert isinstance(result, JointReportExport)
    assert len(model.calls) == 2 and settled.actions[-1] == "close"
    assert result.igdb_projection is not None
    assert result.igdb_projection.version_parent == (100, "Clockwork Orchard")
    assert result.igdb_projection.version_title == "Deluxe Edition"
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    tampered = result.model_dump(mode="json")
    tampered["igdb_projection"]["version_parent"] = [999, "Other game"]
    with pytest.raises((ValueError, JointStop)):
        JointReportExport.model_validate(tampered)


def test_saved_relationship_members_cannot_be_rewritten_without_source_hash() -> None:
    value = generated().model_dump(mode="json")
    value["descriptor"]["scope"]["edition_base"]["bundle_members"].append(
        {
            "igdb_id": 101,
            "title": "Invented pack",
            "game_type": "dlc addon",
            "parent_igdb_id": 100,
        }
    )
    with pytest.raises((ValueError, JointStop)):
        JointReportExport.model_validate(value)
