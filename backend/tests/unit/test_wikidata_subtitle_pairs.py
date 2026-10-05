"""Colon-bearing source pairs preserve base/edition and language boundaries."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.api.bff_neutral_identity import wiki_bindings
from game_market_intel.identity.wikidata import _match_enrichment_projections
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.sources.wikidata_igdb_links import primary_igdb_pair

if TYPE_CHECKING:
    import test_game_identity_matches as matches
    import test_neutral_trial_entry as neutral
    import test_private_research_identity as identity
    import test_research_trial_policy as fixtures
    import test_wikidata_igdb_pairs as pairs
    import test_wikidata_statement_context as context
else:
    from tests.unit import test_game_identity_matches as matches
    from tests.unit import test_neutral_trial_entry as neutral
    from tests.unit import test_private_research_identity as identity
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit import test_wikidata_igdb_pairs as pairs
    from tests.unit import test_wikidata_statement_context as context

TITLE = "Resident Evil 7: Biohazard"
SLUG = "resident-evil-7-biohazard"


def re7_payload() -> dict[str, Any]:
    # Public ID/slug shape observed October5; all other fields are synthetic.
    raw = pairs.payload()
    entity = raw["entities"].pop("Q42")
    entity["id"] = "Q24577667"
    entity["labels"]["en"]["value"] = TITLE
    entity["claims"]["P5794"] = [
        pairs.claim(SLUG + "-gold-edition", "57692"),
        pairs.claim(SLUG, "19562"),
        pairs.claim(SLUG + "-deluxe-edition", "41626"),
    ]
    raw["entities"]["Q24577667"] = entity
    return raw


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("base_present", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_base_and_deluxe_are_selectable_without_merging_editions(
    language: str, base_present: bool, reverse: bool
) -> None:
    raw = re7_payload()
    if reverse:
        raw["entities"]["Q24577667"]["claims"]["P5794"].reverse()
    rows, omitted, _ = _match_enrichment_projections(raw, ("Q24577667",), language)
    assert not omitted
    assert rows[0].igdb_primary_pair == ("19562", "https://www.igdb.com/games/" + SLUG)
    base = matches._igdb_candidate(
        19562, TITLE, qid="Q24577667", entity_class="unknown"
    )
    base = base.model_copy(
        update={
            "identity_provenance": base.identity_provenance.model_copy(
                update={"entity_url": "https://www.igdb.com/games/" + SLUG}
            )
        }
    )
    deluxe = matches._igdb_candidate(
        41626, TITLE + " - Deluxe Edition", qid="Q24577667", entity_class="unknown"
    )
    candidates = (base, deluxe) if base_present else (deluxe,)
    result = asyncio.run(
        matches._service(
            matches._FakeIgdbService(matches._igdb_result(*candidates)),
            matches._FakeWikidataService(
                matches._wikidata_result(
                    matches._wikidata_candidate("Q24577667", TITLE, "video game"),
                    requested_language=language,
                    match_enrichments=rows,
                )
            ),
        ).resolve(matches._request(language=language))
    ).data
    assert len(result.matches) == 2
    assert all(m.capabilities.identity_selectable for m in result.matches)
    assert not any(m.ambiguity_reason_codes for m in result.matches)
    member_ids = {
        r.record_id: str(r.provider_record_id) for r in result.provider_records
    }
    memberships = [{member_ids[r] for r in m.member_record_ids} for m in result.matches]
    assert {"41626"} in memberships
    assert ({"19562", "Q24577667"} if base_present else {"Q24577667"}) in memberships
    assert sum(m.match_classification == "strong_match" for m in result.matches) == int(
        base_present
    )
    retained = next(r for r in result.provider_records if r.provider == "wikidata")
    assert {i.uid for i in retained.external_identifiers} == {"19562", "41626", "57692"}


@pytest.mark.parametrize(
    "label",
    [
        "Resident Evil 7:Biohazard",
        "Resident Evil 7 : Biohazard",
        "Resident Evil 7: Biohazard",
    ],
)
def test_colon_changes_only_the_separator_in_an_existing_pair(label: str) -> None:
    raw = re7_payload()
    raw["entities"]["Q24577667"]["labels"]["en"]["value"] = label
    rows, _, _ = _match_enrichment_projections(raw, ("Q24577667",), "en")
    assert rows[0].igdb_primary_pair == ("19562", "https://www.igdb.com/games/" + SLUG)


@pytest.mark.parametrize(
    "label",
    [
        "Synthetic 2: Quest",
        "Synthetic: Quest Deluxe Edition",
        "Synthetic Δ: Quest",
        "Synthetic/Quest",
        "Synthetic?Quest",
        "Synthetic: Quest ",
    ],
)
def test_colon_does_not_relax_other_identity_guards(label: str) -> None:
    profile = context.project(pairs.payload()).structured_projection
    assert primary_igdb_pair(profile, label) is None


@pytest.mark.parametrize("route", ["igdb", "wikidata"])
@pytest.mark.parametrize("wrong_url", [False, True])
def test_both_preparation_routes_recheck_the_colon_pair(
    monkeypatch: pytest.MonkeyPatch, route: str, wrong_url: bool
) -> None:
    raw = pairs.payload()
    entity = raw["entities"]["Q42"]
    entity["labels"]["en"]["value"] = "Synthetic: Quest"
    if wrong_url:
        entity["claims"]["P5794"][1] = pairs.claim("different-game", "1950")
    monkeypatch.setattr(pairs.MultiWiki, "wikidata_payload", lambda self: raw)
    if route == "igdb":
        monkeypatch.setattr(identity, "Wiki", pairs.MultiWiki)
        if wrong_url:
            with pytest.raises(JointStop, match="identity_conflict"):
                identity.bind("igdb", identity.scope())
        else:
            assert identity.bind("igdb", identity.scope())[0].provider_id == "Q42"
    else:
        monkeypatch.setattr(neutral, "Wiki", pairs.MultiWiki)
        admission = neutral.PreparedAdmission()
        runtime = neutral.runtime(admission, "igdb")
        bindings, exclusions, _ = asyncio.run(
            wiki_bindings(
                runtime,
                fixtures.OWNER,
                neutral.selection(),
                admission.permissions(fixtures.OWNER),
            )
        )
        igdb = next((b for b in bindings if b.stream == "igdb"), None)
        if wrong_url:
            assert igdb is None and any(
                e.reason == "identity_conflict" for e in exclusions
            )
        else:
            assert igdb is not None and igdb.provider_id == "1950"
            assert pairs.BASE_URL in igdb.evidence_references
