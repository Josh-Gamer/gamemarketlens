"""Private selection uses fresh exact cross-IDs and explicit policy versions."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    ResearchTrialWindow,
    TrialSelection,
    trial_scope,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from tools.verification.metadata_research_sources import MetadataTransport

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
    from test_backend_selected_igdb_wikidata_report_api import (
        _external_id,
        _item_value,
        _statement,
    )
    from test_research_trial_transport import Admission
else:
    from tests.integration.test_backend_selected_igdb_wikidata_report_api import (
        _external_id,
        _item_value,
        _statement,
    )
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_research_trial_transport import Admission


def scope(external: tuple[tuple[str, str], ...] = ()) -> JointScope:
    return trial_scope(
        TrialSelection(igdb_id=1950, selected_title="Clockwork Orchard", language="en"),
        fixtures.candidate(external=external),
        revision=1,
        window=fixtures.window(),
        now=fixtures.NOW,
        use_versions=(),
    )


class Wiki(MetadataTransport):
    def __init__(self, kind: str) -> None:
        super().__init__("Clockwork Orchard", 1950, "Q42")
        self.kind = kind
        self.related = kind not in {"name_only", "steam", "steam_conflict"}

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        assert qids == ("Q42",)
        raw = self.wikidata_payload()
        claims = raw["entities"]["Q42"]["claims"]
        if self.kind != "non_game":
            claims["P31"] = [_statement("P31", "wikibase-item", _item_value("Q7889"))]
        if self.kind in {"steam", "steam_conflict", "both_conflict"}:
            claims["P1733"] = [
                _statement(
                    "P1733",
                    "external-id",
                    _external_id("124" if "conflict" in self.kind else "123"),
                )
            ]
        if self.kind == "igdb_conflict":
            self.failure = "relation"
            claims["P5794"] = self.wikidata_payload()["entities"]["Q42"]["claims"][
                "P5794"
            ]
        if self.kind == "missing":
            raw["entities"] = {}
        body = json.dumps(raw).encode("utf-8")
        return WikidataHttpResponse(
            200, "application/json", str(len(body)), False, body
        )


def bind(kind: str, current: JointScope, qid: str | None = "Q42") -> tuple[Any, ...]:
    admission, wiki = Admission(), Wiki(kind)

    async def run() -> tuple[Any, ...]:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission), fixtures.OWNER, wiki
        )
        await transport.begin()
        try:
            return await selected_wikidata_binding(transport, wiki, current, qid)
        finally:
            await transport.close()

    result = asyncio.run(run())
    if result:
        assert [action for action, _ in admission.calls] == [
            "begin",
            "permit",
            "observe",
            "close",
        ]
        assert admission.calls[1][1]["key"] == "wikidata:match_enrichment"
    else:
        assert [action for action, _ in admission.calls] == ["begin", "close"]
    return result


def test_fresh_exact_igdb_binding_records_the_verified_edge() -> None:
    result = bind("igdb", scope())
    assert len(result) == 1
    assert result[0].provider_id == "Q42"
    assert result[0].evidence_references == ("wikidata:Q42/igdb:1950",)


def test_shared_verified_steam_binding_records_both_edges() -> None:
    result = bind("steam", scope((("Steam", "123"),)))
    assert result[0].evidence_references == (
        "wikidata:Q42/steam:123",
        "igdb:1950/steam:123",
    )


@pytest.mark.parametrize(
    "kind",
    [
        "name_only",
        "non_game",
        "missing",
        "igdb_conflict",
        "steam_conflict",
        "both_conflict",
    ],
)
def test_missing_or_conflicting_cross_ids_never_bind_by_title(kind: str) -> None:
    with pytest.raises(JointStop, match="identity_conflict"):
        bind(kind, scope((("Steam", "123"),)))


def test_existing_exact_binding_needs_no_second_fetch_but_rejects_conflict() -> None:
    current = scope((("Wikidata", "Q42"),))
    assert bind("missing", current) == ()
    assert bind("missing", scope(), None) == ()
    with pytest.raises(JointStop, match="identity_conflict"):
        bind("missing", current, "Q99")


def test_three_owners_require_matching_private_policy() -> None:
    config = ResearchTrialConfiguration(
        version="private-research-v2",
        trial_id=fixtures.TRIAL,
        owner_user_id=fixtures.OWNER,
    )
    for owner in (fixtures.OWNER, UUID(int=2), UUID(int=3)):
        raw = fixtures.window().model_dump()
        raw.update(
            version="private-research-v2", owner_user_id=owner, retention_until=None
        )
        receipt = ResearchTrialWindow.model_validate(raw)
        receipt.require_configuration(config)
        receipt.require_active(owner, fixtures.NOW)
        for changed in (
            {"version": "a-only-research-trial-v1"},
            {"trial_id": UUID(int=99)},
        ):
            with pytest.raises(JointStop, match="identity_admission"):
                receipt.require_configuration(config.model_copy(update=changed))
    with pytest.raises(JointStop, match="identity_admission"):
        fixtures.window().require_configuration(config)
