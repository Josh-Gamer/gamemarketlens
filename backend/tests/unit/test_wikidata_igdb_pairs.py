"""Statement-local IDs remain exact through search, preparation and collection."""

from __future__ import annotations

import asyncio
import copy
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.api.bff_neutral_identity import prepare_neutral, wiki_bindings
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.wikidata import _match_enrichment_projections
from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.trial_policy import TrialSelection, trial_scope
from game_market_intel.sources.wikidata_igdb_links import (
    primary_igdb_pair,
    qualified_igdb_pairs,
)
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_game_identity_matches as matches
    import test_joint_neutral_identity as collected
    import test_neutral_trial_entry as neutral
    import test_private_research_identity as identity
    import test_private_source_failures as service
    import test_research_trial_policy as fixtures
    import test_wikidata_game_profile_source as source
    import test_wikidata_statement_context as context
else:
    from tests.unit import test_game_identity_matches as matches
    from tests.unit import test_joint_neutral_identity as collected
    from tests.unit import test_neutral_trial_entry as neutral
    from tests.unit import test_private_research_identity as identity
    from tests.unit import test_private_source_failures as service
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit import test_wikidata_game_profile_source as source
    from tests.unit import test_wikidata_statement_context as context

BASE_URL = "https://www.igdb.com/games/synthetic-quest"


def claim(slug: str, number: str) -> dict[str, Any]:
    return source._statement(
        "P5794",
        "external-id",
        {"type": "string", "value": slug},
        qualifiers={
            "P9043": [
                source._qualifier(
                    "P9043", "external-id", {"type": "string", "value": number}
                )
            ]
        },
    )


def payload() -> dict[str, Any]:
    value = identity.Wiki("igdb").wikidata_payload()
    entity = value["entities"]["Q42"]
    entity["labels"]["en"]["value"] = "Synthetic Quest"
    entity["aliases"]["en"] = [{"language": "en", "value": "Clockwork Orchard"}]
    entity["claims"]["P31"] = [
        source._statement("P31", "wikibase-item", source._item("Q7889"))
    ]
    entity["claims"]["P5794"] = [
        claim("synthetic-quest-collectors-edition", "2999"),
        claim("synthetic-quest", "1950"),
    ]
    return value


class MultiWiki(identity.Wiki):
    def __init__(self, kind: str = "igdb") -> None:
        super().__init__(kind)

    def wikidata_payload(self) -> dict[str, Any]:
        return payload()


@pytest.mark.parametrize("reverse", [False, True])
def test_complete_pairs_keep_all_ids_and_ignore_source_order(reverse: bool) -> None:
    raw = payload()
    if reverse:
        raw["entities"]["Q42"]["claims"]["P5794"].reverse()
    profile = context.project(raw).structured_projection
    assert set(profile.igdb_game_ids) == {"1950", "2999"}
    assert qualified_igdb_pairs(profile) == (
        ("1950", BASE_URL),
        ("2999", BASE_URL + "-collectors-edition"),
    )
    assert primary_igdb_pair(profile, "Synthetic Quest") == ("1950", BASE_URL)
    rows, omitted, _ = _match_enrichment_projections(raw, ("Q42",), "zh-TW")
    assert not omitted and rows[0].igdb_primary_pair == ("1950", BASE_URL)


@pytest.mark.parametrize(
    "mutation",
    [
        "same_slug",
        "same_id",
        "missing_qualifier",
        "multiple_qualifiers",
        "other_qualifier",
        "unsupported_qualifier",
        "unsafe_slug",
        "unknown_id",
        "unqualified_statement",
    ],
)
def test_incomplete_or_non_injective_pairs_never_resolve(mutation: str) -> None:
    raw = payload()
    rows = raw["entities"]["Q42"]["claims"]["P5794"]
    if mutation == "same_slug":
        rows[0]["mainsnak"]["datavalue"]["value"] = "synthetic-quest"
    elif mutation == "same_id":
        rows.append(claim("another-slug", "1950"))
    elif mutation == "missing_qualifier":
        rows[0].pop("qualifiers")
    elif mutation == "multiple_qualifiers":
        rows[0]["qualifiers"]["P9043"].append(
            copy.deepcopy(rows[1]["qualifiers"]["P9043"][0])
        )
    elif mutation in {"other_qualifier", "unsupported_qualifier"}:
        prop = "P400" if mutation == "other_qualifier" else "P99999"
        rows[0]["qualifiers"][prop] = [
            source._qualifier(prop, "wikibase-item", source._item("Q10"))
        ]
    elif mutation == "unsafe_slug":
        rows[0]["mainsnak"]["datavalue"]["value"] = "synthetic-quest?edition=2"
    elif mutation == "unknown_id":
        rows[0]["qualifiers"]["P9043"] = [
            {
                "property": "P9043",
                "snaktype": "somevalue",
                "datatype": "external-id",
            }
        ]
    else:
        extra = claim("unknown-version", "3000")
        extra.pop("qualifiers")
        rows.append(extra)
    projected = context.project(raw).structured_projection
    assert qualified_igdb_pairs(projected) == ()
    assert primary_igdb_pair(projected, "Synthetic Quest") is None


@pytest.mark.parametrize("missing", ["context", "one_pair", "limit", "label"])
def test_context_loss_or_unproved_label_keeps_ambiguity(missing: str) -> None:
    projection = context.project(payload()).structured_projection
    label = "Synthetic Quest"
    if missing == "context":
        projection = replace(projection, statement_contexts=None)
    elif missing == "one_pair":
        projection = replace(
            projection,
            statement_contexts=tuple(
                row
                for row in projection.statement_contexts or ()
                if row.mainsnak.value != "synthetic-quest-collectors-edition"
            ),
        )
    elif missing == "limit":
        projection = replace(
            projection,
            projection_limitations=(
                {"code": "property_projected_bound", "property_id": "P9043"},
            ),
        )
    else:
        label = "Synthetic Quest II"
    assert primary_igdb_pair(projection, label) is None


def stardew_payload(*, complete: bool) -> dict[str, Any]:
    # Synthetic statements and QIDs. The production search retained no raw claims.
    raw = payload()
    entity = raw["entities"]["Q42"]
    entity["labels"]["en"]["value"] = "Stardew Valley"
    entity["aliases"] = {}
    entity["claims"]["P5794"] = [
        claim("stardew-valley-collectors-edition", "42895"),
        claim("stardew-valley" if complete else "another-edition", "17000"),
    ]
    return raw


@pytest.mark.parametrize("complete", [True, False])
def test_stardew_distinguishes_provider_rank_from_verified_pairs(
    complete: bool,
) -> None:
    raw = stardew_payload(complete=complete)
    rows, omitted, _ = _match_enrichment_projections(raw, ("Q42",), "zh-Hans")
    assert not omitted and set(rows[0].igdb_game_ids) == {"17000", "42895"}
    base = matches._igdb_candidate(17000, "Stardew Valley", qid="Q42")
    base = base.model_copy(
        update={
            "identity_provenance": base.identity_provenance.model_copy(
                update={"entity_url": "https://www.igdb.com/games/stardew-valley"}
            )
        }
    )
    edition = matches._igdb_candidate(
        42895, "Stardew Valley Collector's Edition", version_parent=17000
    )
    wiki = matches._wikidata_result(
        matches._wikidata_candidate("Q42", "星露谷物语", "video game"),
        matches._wikidata_candidate(
            "Q43", "Stardew Valley Character Creator", "video game"
        ),
        requested_language="zh-Hans",
        match_enrichments=rows,
    )
    request = matches._request(language="zh-Hans").model_copy(
        update={"game_name": base.canonical_title}
    )
    result = asyncio.run(
        matches._service(
            matches._FakeIgdbService(matches._igdb_result(base, edition)),
            matches._FakeWikidataService(wiki),
        ).resolve(request)
    ).data
    providers = [r for r in result.provider_records if r.provider == "igdb"]
    assert [r.provider_record_id for r in providers] == [17000, 42895]
    by_id = {rid: m for m in result.matches for rid in m.member_record_ids}
    main, other = (by_id[r.record_id] for r in providers)
    assert main != other
    if complete:
        assert main.match_classification == "strong_match"
        assert main == result.matches[0]
        assert other.match_classification == "single_source"
        assert other.capabilities.identity_selectable
    else:
        assert result.matches[0].display_title == "Stardew Valley Character Creator"
        for unresolved in (main, other):
            assert unresolved.match_classification == "unresolved"
            assert not unresolved.capabilities.identity_selectable
            assert not unresolved.hard_conflict_reason_codes
            assert set(unresolved.ambiguity_reason_codes) == {
                "multiple_igdb_identifiers_on_wikidata",
                "one_to_many_identifier_ambiguity",
            }
        assert not any(m.match_classification == "strong_match" for m in result.matches)


@pytest.mark.parametrize("complete", [False, True])
def test_stardew_native_wiki_rechecks_game_and_excludes_unproved_edge(
    monkeypatch: pytest.MonkeyPatch, complete: bool
) -> None:
    raw = stardew_payload(complete=complete)
    monkeypatch.setattr(MultiWiki, "wikidata_payload", lambda self: raw)
    monkeypatch.setattr(neutral, "Wiki", MultiWiki)
    admission = neutral.PreparedAdmission()
    runtime = neutral.runtime(admission, "igdb")
    selected = neutral.selection().model_copy(
        update={"selected_title": "Stardew Valley", "exclude_ambiguous_igdb": True}
    )
    prepared = asyncio.run(prepare_neutral(runtime, fixtures.OWNER, selected))
    assert not prepared.report_generated
    assert prepared.fresh_source_requests == 1
    assert prepared.bound_streams == ("wikidata",)
    assert [(e.stream, e.reason) for e in admission.scopes[0].binding_exclusions] == [
        ("igdb", "binding_unverified")
    ]
    raw["entities"]["Q42"]["labels"]["en"]["value"] = "Stardew Valley Expanded"
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(prepare_neutral(runtime, fixtures.OWNER, selected))
    assert len(admission.scopes) == 1


@pytest.mark.parametrize("edition", [False, True])
def test_stardew_exact_igdb_selection_excludes_disputed_wiki_even_on_refresh(
    edition: bool,
) -> None:
    admission = neutral.PreparedAdmission()
    number = 42895 if edition else 17000
    title = "Stardew Valley Collector's Edition" if edition else "Stardew Valley"
    selected = TrialSelection(
        igdb_id=number,
        selected_title=title,
        language="zh-CN",
        exclude_ambiguous_wikidata=True,
    )
    fresh = matches._igdb_candidate(
        number, title, qid="Q42", version_parent=17000 if edition else None
    )

    def prepare(candidate: IdentityCandidate, **changes: Any) -> JointScope:
        return trial_scope(
            selected.model_copy(update=changes),
            candidate,
            revision=1,
            now=fixtures.NOW,
            window=admission.window(fixtures.OWNER),
            use_versions=(),
        )

    scope = prepare(fresh)
    assert scope.research_object.canonical_source_id == str(number)
    assert [b.stream for b in scope.bindings] == ["igdb"]
    assert scope.bindings[0].edition == ("selected_edition" if edition else "base_game")
    assert [(e.stream, e.reason) for e in scope.binding_exclusions] == [
        ("wikidata", "binding_unverified")
    ]
    with pytest.raises(JointStop, match="identity_conflict"):
        prepare(fresh, selected_title="Stardew Valley Expanded")
    with pytest.raises(JointStop, match="identity_conflict"):
        prepare(fresh, igdb_id=999)
    with pytest.raises(JointStop, match="identity_admission"):
        prepare(fresh, wikidata_qid="Q42")
    with pytest.raises(JointStop, match="identity_admission"):
        selected.require_selection_scope(fixtures.window())


def test_search_matches_base_pair_and_preserves_collectors_record() -> None:
    rows, _, _ = _match_enrichment_projections(payload(), ("Q42",), "en")
    base = matches._igdb_candidate(1950, "Synthetic Quest", qid="Q42")
    base = base.model_copy(
        update={
            "identity_provenance": base.identity_provenance.model_copy(
                update={"entity_url": BASE_URL}
            )
        }
    )
    edition = matches._igdb_candidate(
        2999, "Synthetic Quest Collectors Edition", qid="Q42", version_parent=1950
    )
    wiki = matches._wikidata_result(
        matches._wikidata_candidate("Q42", "Synthetic Quest", "video game"),
        match_enrichments=rows,
    )
    result = asyncio.run(
        matches._service(
            matches._FakeIgdbService(matches._igdb_result(base, edition)),
            matches._FakeWikidataService(wiki),
        ).resolve(matches._request())
    ).data
    strong = [m for m in result.matches if m.match_classification == "strong_match"]
    assert len(strong) == 1 and len(strong[0].member_record_ids) == 2
    assert len(result.provider_records) == 3 and len(result.matches) == 2
    retained = next(r for r in result.provider_records if r.provider == "wikidata")
    assert {i.uid for i in retained.external_identifiers} == {"1950", "2999"}
    ambiguous = asyncio.run(
        matches._service(
            matches._FakeIgdbService(matches._igdb_result(base, edition)),
            matches._FakeWikidataService(
                replace(
                    wiki, match_enrichments=(replace(rows[0], igdb_primary_pair=None),)
                )
            ),
        ).resolve(matches._request())
    ).data
    assert ambiguous.aggregation_revision != result.aggregation_revision
    assert not any(m.match_classification == "strong_match" for m in ambiguous.matches)


def test_igdb_preparation_accepts_exact_pair_but_not_a_different_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_payload = payload()
    monkeypatch.setattr(MultiWiki, "wikidata_payload", lambda self: original_payload)
    monkeypatch.setattr(identity, "Wiki", MultiWiki)
    bound = identity.bind("igdb", identity.scope())
    assert bound[0].provider_id == "Q42"
    original_payload["entities"]["Q42"]["claims"]["P5794"][1] = claim("other", "1950")
    with pytest.raises(JointStop, match="identity_conflict"):
        identity.bind("igdb", identity.scope())


@pytest.mark.parametrize("wrong", [None, "url", "type", "reverse_id"])
def test_wikidata_preparation_rechecks_one_exact_candidate(
    monkeypatch: pytest.MonkeyPatch, wrong: str | None
) -> None:
    original_payload = payload()
    monkeypatch.setattr(MultiWiki, "wikidata_payload", lambda self: original_payload)
    monkeypatch.setattr(neutral, "Wiki", MultiWiki)
    original_candidate = fixtures.candidate
    calls: list[int] = []

    def candidate(*args: Any, **kwargs: Any) -> IdentityCandidate:
        value = original_candidate(*args, **kwargs)
        calls.append(value.source_game_id)
        if wrong == "url":
            value = value.model_copy(
                update={
                    "identity_provenance": value.identity_provenance.model_copy(
                        update={"entity_url": BASE_URL + "-other"}
                    )
                }
            )
        elif wrong == "type":
            value = value.model_copy(update={"entity_class": "bundle"})
        elif wrong == "reverse_id":
            value = original_candidate(external=(("Wikidata", "Q99"),))
        return value

    monkeypatch.setattr(fixtures, "candidate", candidate)
    admission = neutral.PreparedAdmission()
    runtime = neutral.runtime(admission, "igdb")
    bindings, excluded, _ = asyncio.run(
        wiki_bindings(
            runtime,
            fixtures.OWNER,
            neutral.selection(),
            admission.permissions(fixtures.OWNER),
        )
    )
    assert calls == [1950]
    igdb = next((b for b in bindings if b.stream == "igdb"), None)
    if wrong:
        assert igdb is None and any(e.reason == "identity_conflict" for e in excluded)
    else:
        assert igdb is not None
        assert igdb.evidence_references == ("wikidata:Q42/igdb:1950", BASE_URL)


class PairFixtures(JointFixtures):
    def __init__(self, wrong: bool = False, slug: str = "synthetic-quest") -> None:
        super().__init__()
        self.wrong = wrong
        self.slug = slug

    def transport(self, stream: Stream) -> httpx.MockTransport:
        base = super().transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            response = await base.handle_async_request(request)
            if stream == "wikidata" and request.url.params["props"] != "labels":
                raw = response.json()
                raw["entities"]["Q42"]["claims"]["P5794"] = payload()["entities"][
                    "Q42"
                ]["claims"]["P5794"]
                raw["entities"]["Q42"]["claims"]["P31"] = payload()["entities"]["Q42"][
                    "claims"
                ]["P31"]
                raw["entities"]["Q42"]["claims"]["P5794"][1] = claim(
                    "other" if self.wrong else self.slug, "1950"
                )
                return httpx.Response(200, json=raw)
            return response

        return httpx.MockTransport(wire)


@pytest.mark.parametrize("canonical", ["igdb", "wikidata"])
@pytest.mark.parametrize("wrong", [False, True])
def test_collection_and_saved_roundtrip_recheck_pairs(
    canonical: str, wrong: bool
) -> None:
    fixture = PairFixtures(
        wrong, "synthetic" if canonical == "igdb" else "synthetic-quest"
    )
    admission = service.Admission()
    if canonical == "wikidata":
        admission.scope = collected.neutral_scope("Wikidata", auxiliary_igdb=True)
        admission.scope = admission.scope.model_copy(
            update={
                "bindings": tuple(
                    binding.model_copy(
                        update={
                            "evidence_references": (
                                *binding.evidence_references,
                                BASE_URL,
                            )
                        }
                    )
                    if binding.stream == "igdb"
                    else binding
                    for binding in admission.scope.bindings
                )
            }
        )
    if wrong and canonical == "wikidata":
        with pytest.raises(JointStop, match="identity_conflict"):
            service.run(fixture, admission)
        return
    result, _, _ = service.run(fixture, admission)
    assert isinstance(result, JointReportExport)
    outcome = next(o for o in result.outcomes if o.stream == "wikidata")
    if wrong:
        assert outcome.reason == "identity_conflict"
    else:
        assert outcome.disposition == "acquired"
        assert result.wikidata_projection is not None
        assert set(result.wikidata_projection.igdb_game_ids) == {"1950", "2999"}
        assert JointReportExport.model_validate_json(result.model_dump_json()) == result
