"""Cross-source entry keeps verified titles and distinct derivative identities."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast

import httpx
import pytest

from game_market_intel.api.bff_neutral_identity import prepare_neutral
from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    import test_joint_neutral_identity as neutral
    import test_joint_steam_supplement as supplement
    import test_neutral_trial_entry as entry
    import test_private_research_identity as private
    import test_research_trial_policy as fixtures
    from test_research_trial_transport import Admission
    from test_wikidata_default_titles import DefaultLanguageWiki
else:
    from tests.unit import test_joint_neutral_identity as neutral
    from tests.unit import test_joint_steam_supplement as supplement
    from tests.unit import test_neutral_trial_entry as entry
    from tests.unit import test_private_research_identity as private
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_research_trial_transport import Admission
    from tests.unit.test_wikidata_default_titles import DefaultLanguageWiki


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_igdb_wikidata_fallback_keeps_steam_alias_after_saved_scope(
    language: str,
) -> None:
    admission = Admission()
    wiki = DefaultLanguageWiki("both_conflict")
    current = private.scope().model_copy(update={"locale": language})

    async def bind() -> JointScope:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission), fixtures.OWNER, wiki
        )
        await transport.begin()
        try:
            added = await selected_wikidata_binding(
                transport, wiki, current, "Q42", auxiliary_conflicts=True
            )
        finally:
            await transport.close()
        return JointScope.model_validate_json(
            current.model_copy(
                update={"bindings": (*current.bindings, *added)}
            ).model_dump_json()
        )

    saved = asyncio.run(bind())
    binding = next(b for b in saved.bindings if b.stream == "steam_store")
    assert binding.provider_id == "124"
    assert binding.evidence_references == (
        "wikidata:Q42/igdb:1950",
        "wikidata:Q42/steam:124",
    )
    assert "CLOCKWORK ORCHARD Δ" in binding.verified_title_aliases
    assert (
        next(
            b for b in saved.bindings if b.stream == "steam_reviews"
        ).verified_title_aliases
        == ()
    )
    page = supplement.PAGE.replace("123456", "124").replace(
        "Clockwork Orchard", "CLOCKWORK ORCHARD Δ"
    )
    parsed = project_steam_store_html(
        page,
        steam_app_id=124,
        expected_title=binding.selected_title or "",
        retrieved_at=fixtures.NOW,
        allow_title_case_variants=True,
        verified_title_aliases=binding.verified_title_aliases,
    )
    assert parsed.validated_title == "CLOCKWORK ORCHARD Δ"
    for invalid in (
        page.replace("/app/124/", "/app/999/"),
        page.replace("CLOCKWORK ORCHARD Δ", "Other Game Δ"),
    ):
        with pytest.raises(SteamStoreHtmlProjectionError):
            project_steam_store_html(
                invalid,
                steam_app_id=124,
                expected_title=binding.selected_title or "",
                retrieved_at=fixtures.NOW,
                allow_title_case_variants=True,
                verified_title_aliases=binding.verified_title_aliases,
            )
    assert [name for name, _ in admission.calls].count("permit") == 1


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("kind", ["remake", "remaster", "port"])
@pytest.mark.parametrize("has_parent", [False, True])
def test_wikidata_entry_keeps_exact_derivative_and_saved_binding(
    monkeypatch: pytest.MonkeyPatch, language: str, kind: str, has_parent: bool
) -> None:
    monkeypatch.setattr(entry, "Wiki", DefaultLanguageWiki)
    data = fixtures.candidate(external=(("Steam", "124"),)).model_dump()
    data["entity_class"] = kind
    if has_parent:
        data["version_or_parent_context"]["parent_game"] = {
            "source_game_id": 99,
            "name": "Original Game",
        }
    chosen = IdentityCandidate.model_validate(data)

    def candidate(*, external: tuple[tuple[str, str], ...] = ()) -> IdentityCandidate:
        return chosen

    monkeypatch.setattr(fixtures, "candidate", candidate)
    admission = entry.PreparedAdmission()
    selected = entry.selection().model_copy(update={"language": language})
    result = asyncio.run(
        prepare_neutral(
            entry.runtime(admission, "both_conflict"), fixtures.OWNER, selected
        )
    )
    saved = JointScope.model_validate_json(admission.scopes[-1].model_dump_json())
    assert saved.research_object.canonical_source == "Wikidata"
    assert saved.research_object.canonical_source_id == "Q42"
    binding = next(b for b in saved.bindings if b.stream == "igdb")
    assert binding.provider_id == "1950"
    assert binding.game_type == kind
    assert binding.selected_title == "Clockwork Orchard"
    assert not any(e.stream == "igdb" for e in result.binding_exclusions)
    assert (saved.edition_base, saved.steam_edition) == (None, None)


def derivative_scope(source: Literal["Wikidata", "Steam"], kind: str) -> JointScope:
    selected = neutral.neutral_scope(source, auxiliary_igdb=True)
    return JointScope.model_validate(
        {
            **selected.model_dump(),
            "bindings": tuple(
                {**b.model_dump(), "game_type": kind}
                if b.stream == "igdb"
                else b.model_dump()
                for b in selected.bindings
            ),
        }
    )


@pytest.mark.parametrize("source", ["Wikidata", "Steam"])
@pytest.mark.parametrize("kind", ["remake", "remaster", "port"])
@pytest.mark.parametrize("has_parent", [False, True])
def test_neutral_derivative_collects_and_reopens_complete_report(
    source: Literal["Wikidata", "Steam"], kind: str, has_parent: bool, tmp_path: Path
) -> None:
    selected = derivative_scope(source, kind)
    fixture = neutral.JointFixtures()

    def transport(stream: Stream) -> httpx.MockTransport:
        base = fixture.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if stream == "igdb" and request.url.path == "/v4/games":
                payload = response.json()
                payload[0]["game_type"] = {"type": kind.title()}
                if has_parent:
                    payload[0]["parent_game"] = {"id": 99, "name": "Original Game"}
                return httpx.Response(200, json=payload)
            return response

        return httpx.MockTransport(wire)

    result, admission, model = neutral.run_neutral(
        selected, fixture, transport=transport
    )
    assert isinstance(result, JointReportExport)
    assert result.igdb_projection is not None
    assert result.igdb_projection.game_type == kind.title()
    assert result.igdb_projection.parent_game == (
        (99, "Original Game") if has_parent else None
    )
    assert (
        next(
            b.provider_id
            for b in result.descriptor.scope.bindings
            if b.stream == "igdb"
        )
        == "1950"
    )
    assert result.report.research_object.canonical_source == source
    outcome = next(o for o in result.outcomes if o.stream == "igdb")
    assert outcome.disposition == "acquired" and outcome.coverage == "complete"
    assert len(model.calls) == 2
    assert admission.actions[-1] == "close"
    saved = JointReportExport.model_validate_json(result.model_dump_json())
    assert saved == result
    assert saved.descriptor.scope.sha256 == selected.sha256
    (tmp_path / f"{source}-{kind}.json").write_text(
        saved.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )


@pytest.mark.parametrize("kind", ["remake", "remaster", "port"])
@pytest.mark.parametrize(
    "mutation",
    [
        {"id": 99},
        {"name": "Original Game"},
        {"game_type": {"type": "Main Game"}},
        {
            "game_type": {"type": "Main Game"},
            "parent_game": {"id": 99, "name": "Original Game"},
        },
        {"version_parent": {"id": 99, "name": "Original Game"}},
        {"version_title": "Deluxe"},
    ],
)
def test_neutral_derivative_rejects_changed_collected_identity(
    kind: str, mutation: dict[str, Any]
) -> None:
    selected = derivative_scope("Wikidata", kind)
    row = {
        "id": 1950,
        "name": "Clockwork Orchard",
        "url": "https://www.igdb.com/games/synthetic-quest",
        "game_type": {"type": kind.title()},
        **mutation,
    }
    with pytest.raises(JointStop, match="identity_conflict"):
        JointIgdbIdentityAdapter(selected, auxiliary_conflicts=True).project(
            [row], 1950, retrieved_at=fixtures.NOW
        )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    "mismatch",
    ["parent_game", "version_parent", "version_title", "reverse", "id", "dlc"],
)
def test_neutral_preparation_retains_conflict_and_edition_guards(
    monkeypatch: pytest.MonkeyPatch, language: str, mismatch: str
) -> None:
    monkeypatch.setattr(entry, "Wiki", DefaultLanguageWiki)
    links = (
        (("Steam", "124"), ("Wikidata", "Q99"))
        if mismatch == "reverse"
        else (("Steam", "124"),)
    )
    data = fixtures.candidate(external=links).model_dump()
    data["entity_class"] = (
        "DLC"
        if mismatch == "dlc"
        else "main/base game"
        if mismatch == "parent_game"
        else "remake"
    )
    if mismatch == "id":
        data["source_game_id"] = 99
    elif mismatch in {"parent_game", "version_parent", "version_title"}:
        data["version_or_parent_context"][mismatch] = (
            "Deluxe"
            if mismatch == "version_title"
            else {"source_game_id": 99, "name": "Original Game"}
        )
    chosen = IdentityCandidate.model_validate(data)

    def candidate(*, external: tuple[tuple[str, str], ...] = ()) -> IdentityCandidate:
        return chosen

    monkeypatch.setattr(fixtures, "candidate", candidate)
    admission = entry.PreparedAdmission()
    result = asyncio.run(
        prepare_neutral(
            entry.runtime(admission, "both_conflict"),
            fixtures.OWNER,
            entry.selection().model_copy(update={"language": language}),
        )
    )
    assert ("igdb", "identity_conflict") in {
        (e.stream, e.reason) for e in result.binding_exclusions
    }
    assert all(b.stream != "igdb" for b in admission.scopes[-1].bindings)
