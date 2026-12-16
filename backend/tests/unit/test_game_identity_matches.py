from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any, Literal, cast

import pytest

from game_market_intel.identity.game_match_models import (
    GameIdentityMatchResolveRequest,
    ProviderTerminalStatus,
)
from game_market_intel.identity.game_matches import (
    AGGREGATE_OVERALL_TIMEOUT_SECONDS,
    GameIdentityMatchService,
    GameIdentityMatchServiceError,
    _aggregate_warnings,
    classify_wikidata_game_likeness,
)
from game_market_intel.identity.models import (
    IdentityAttribution,
    IdentityCandidate,
    IdentityExternalId,
    IdentityNamedReference,
    IdentityProvenance,
    IdentityReleaseContext,
    IdentityResolveData,
    IdentityVersionContext,
)
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
)
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
    WikidataMatchEnrichment,
)
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityAttribution,
    WikidataIdentityCandidate,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
)


def _igdb_candidate(
    source_game_id: int,
    title: str,
    *,
    aliases: tuple[str, ...] = (),
    qid: str | None = None,
    version_title: str | None = None,
    version_parent: int | None = None,
    parent_game: int | None = None,
    entity_class: str = "main/base game",
    first_release_date: int = 1_700_000_000,
) -> IdentityCandidate:
    return IdentityCandidate(
        candidate_id=f"idc-{source_game_id:012x}",
        source_game_id=source_game_id,
        canonical_title=title,
        alternative_titles=aliases,
        localized_titles=(),
        entity_class=cast(Any, entity_class),
        entity_status="released",
        version_or_parent_context=IdentityVersionContext(
            version_title=version_title,
            version_parent=(
                IdentityNamedReference(
                    source_game_id=version_parent,
                    name="Synthetic Parent",
                )
                if version_parent is not None
                else None
            ),
            parent_game=(
                IdentityNamedReference(
                    source_game_id=parent_game,
                    name="Synthetic Parent Game",
                )
                if parent_game is not None
                else None
            ),
        ),
        developer_names=("Synthetic Studio",),
        publisher_names=("Synthetic Publisher",),
        platforms=("PC",),
        release_context=IdentityReleaseContext(
            first_release_date=first_release_date,
            releases=(),
        ),
        external_ids=((IdentityExternalId(source="Wikidata", uid=qid),) if qid else ()),
        identity_provenance=IdentityProvenance(
            source_game_id=source_game_id,
            entity_url=f"https://www.igdb.com/games/synthetic-{source_game_id}",
        ),
        match_reasons=(),
        ambiguity_notes=(),
    )


def _wikidata_candidate(
    qid: str, title: str, description: str | None
) -> WikidataIdentityCandidate:
    numeric = int(qid[1:])
    return WikidataIdentityCandidate(
        candidate_id=f"wdc-{numeric:012x}",
        wikidata_id=qid,
        display_title=title,
        description=description,
        identity_provenance=WikidataIdentityProvenance(
            wikidata_id=qid,
            entity_url=f"https://www.wikidata.org/wiki/{qid}",
        ),
    )


def _igdb_result(*candidates: IdentityCandidate) -> IdentityServiceResult:
    return IdentityServiceResult(
        data=IdentityResolveData(
            request_mode="name",
            candidates=candidates,
            attribution=IdentityAttribution(),
        )
    )


def _wikidata_result(
    *candidates: WikidataIdentityCandidate,
    requested_language: str = "en",
    match_enrichments: tuple[WikidataMatchEnrichment, ...] = (),
) -> WikidataIdentityServiceResult:
    return WikidataIdentityServiceResult(
        data=WikidataIdentityResolveData(
            requested_language=requested_language,
            candidates=candidates,
            attribution=WikidataIdentityAttribution(),
        ),
        match_enrichments=match_enrichments,
    )


def _wikidata_enrichment(
    qid: str,
    *,
    titles: tuple[str, ...],
    year: int | None = None,
    igdb_game_ids: tuple[str, ...] = (),
    is_video_game: bool = True,
) -> WikidataMatchEnrichment:
    return WikidataMatchEnrichment(
        wikidata_id=qid,
        titles=titles,
        first_release_year=year,
        entity_class="video game" if is_video_game else None,
        is_video_game=is_video_game,
        igdb_game_ids=igdb_game_ids,
    )


@dataclass
class _FakeIgdbService:
    result: IdentityServiceResult | None = None
    error: IdentityServiceError | None = None
    delay: float = 0.0
    calls: int = 0

    async def resolve(self, _request: object) -> IdentityServiceResult:
        self.calls += 1
        await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


@dataclass
class _FakeWikidataService:
    result: WikidataIdentityServiceResult | None = None
    error: WikidataIdentityServiceError | None = None
    delay: float = 0.0
    calls: int = 0

    async def resolve_for_matching(
        self, _request: object
    ) -> WikidataIdentityServiceResult:
        self.calls += 1
        await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


def _service(
    igdb: _FakeIgdbService,
    wikidata: _FakeWikidataService,
) -> GameIdentityMatchService:
    return GameIdentityMatchService(
        cast(IdentityResolverService, igdb),
        cast(WikidataIdentityService, wikidata),
    )


def _request(*, language: str = "en") -> GameIdentityMatchResolveRequest:
    return GameIdentityMatchResolveRequest(
        game_name="Synthetic Lantern", language=language
    )


def _async_test[T](
    function: Callable[[], Coroutine[Any, Any, T]],
) -> Callable[[], None]:
    def wrapper() -> None:
        asyncio.run(function())

    wrapper.__name__ = function.__name__
    return wrapper


def test_scoped_igdb_search_never_dispatches_wikidata() -> None:
    igdb = _FakeIgdbService(
        result=_igdb_result(_igdb_candidate(1950, "Synthetic Lantern"))
    )
    wikidata = _FakeWikidataService()
    service = GameIdentityMatchService(
        cast(IdentityResolverService, igdb),
        cast(WikidataIdentityService, wikidata),
        igdb_only=True,
    )
    result = asyncio.run(service.resolve(_request()))
    assert igdb.calls == 1 and wikidata.calls == 0
    assert {record.provider for record in result.data.provider_records} == {"igdb"}
    statuses = {item.provider: item for item in result.data.provider_statuses}
    assert statuses["wikidata"].status == "unavailable"
    assert statuses["wikidata"].error_category == "identity_configuration"


@pytest.mark.parametrize(
    ("description", "requested_language", "expected"),
    [
        ("2026 video game", "en", "likely_game"),
        ("computer-game released in 2026", "en", "likely_game"),
        ("first-person shooter video game", "en", "likely_game"),
        ("third-person action video game", "en", "likely_game"),
        ("first person shooter video game", "en", "likely_game"),
        ("third person action video game", "en", "likely_game"),
        ("non-human protagonist video game", "en", "likely_game"),
        ("2026 film", "en", "likely_non_game"),
        ("American person", "en", "likely_non_game"),
        ("human", "en", "likely_non_game"),
        ("television series", "en", "likely_non_game"),
        ("videogame-like topic", "en", "uncertain"),
        ("电子游戏", "en", "likely_game"),
        ("電子遊戲", "en", "likely_game"),
        ("電子遊戲", "zh-Hant", "likely_game"),
        ("2023年發行的電腦遊戲", "zh-Hans", "likely_game"),
        ("2014年小說", "en", "likely_non_game"),
        ("電子遊戲改編電影", "zh-Hant", "uncertain"),
        ("遊戲角色", "zh-Hant", "uncertain"),
        (None, "en", "uncertain"),
        ("film adaptation of a video game", "en", "uncertain"),
        ("fictional person in a video game", "en", "uncertain"),
        ("2023年发行的电子游戏", "zh-Hans", "likely_game"),
        ("一款动作冒险视频游戏", "zh-Hans", "likely_game"),
        ("video game", "zh-Hans", "likely_game"),
        ("一部动作电影", "zh-Hans", "likely_non_game"),
        ("改编自电子游戏的电影", "zh-Hans", "uncertain"),
        ("电子游戏中的虚构人物", "zh-Hans", "uncertain"),
        ("游戏角色", "zh-Hans", "uncertain"),
    ],
)
def test_game_likeness_phrase_policy_is_high_precision(
    description: str | None,
    requested_language: str,
    expected: Literal["likely_game", "uncertain", "likely_non_game"],
) -> None:
    assert (
        classify_wikidata_game_likeness(
            description,
            requested_language=requested_language,
        )[0]
        == expected
    )


@_async_test
async def test_zh_hans_game_description_becomes_selectable_without_schema_change() -> (
    None
):
    result = await _service(
        _FakeIgdbService(_igdb_result()),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate(
                    "Q101",
                    "Synthetic Lantern",
                    "一款动作冒险视频游戏",
                ),
                requested_language="zh-Hans",
            )
        ),
    ).resolve(_request(language="zh-Hans"))
    assert [status.status for status in result.data.provider_statuses] == [
        "completed",
        "empty",
    ]
    record = result.data.provider_records[0]
    assert record.provider == "wikidata"
    assert record.game_likeness == "likely_game"
    assert record.game_likeness_reason_code == "wikidata_high_precision_game_phrase"
    match = result.data.matches[0]
    assert match.match_classification == "single_source"
    assert match.capabilities.identity_selectable is True
    assert match.capabilities.source_coverage_available == ("wikidata",)


@_async_test
async def test_exact_shared_qid_creates_strong_match_and_preserves_records() -> None:
    service = _service(
        _FakeIgdbService(_igdb_result(_igdb_candidate(101, "Lantern", qid="Q101"))),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "Project Lantern", "video game")
            )
        ),
    )
    result = await service.resolve(_request())
    assert len(result.data.provider_records) == 2
    assert len(result.data.matches) == 1
    match = result.data.matches[0]
    assert match.match_classification == "strong_match"
    assert match.match_reason_codes == ("exact_shared_wikidata_identifier",)
    assert match.capabilities.identity_selectable is True
    assert match.capabilities.runtime_report_supported is True
    assert match.capabilities.runtime_report_reason_code == (
        "current_igdb_wikidata_profile_report_on_primary_route"
    )
    assert match.capabilities.report_generation_reason_code == (
        "explicit_generate_preflight_required"
    )
    assert match.capabilities.report_generation_ready is False
    assert match.capabilities.source_coverage_available == ("wikidata", "igdb")
    assert {record.provider for record in result.data.provider_records} == {
        "igdb",
        "wikidata",
    }
    assert [status.message for status in result.data.provider_statuses] == [
        "Wikidata returned 1 bounded identity record(s).",
        "IGDB returned 1 bounded identity record(s).",
    ]
    assert "Igdb" not in result.data.model_dump_json()


@_async_test
async def test_exact_reverse_igdb_id_creates_strong_match() -> None:
    result = await _service(
        _FakeIgdbService(_igdb_result(_igdb_candidate(101, "English Title"))),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "完全不同的标题", None),
                requested_language="zh-Hans",
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q101",
                        titles=("完全不同的标题",),
                        igdb_game_ids=("101",),
                    ),
                ),
            )
        ),
    ).resolve(_request(language="zh-Hans"))

    assert len(result.data.matches) == 1
    match = result.data.matches[0]
    assert match.match_classification == "strong_match"
    assert match.match_reason_codes == ("exact_shared_igdb_identifier",)


@_async_test
async def test_exact_reverse_igdb_id_overrides_only_parent_game_context() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    132181,
                    "Resident Evil 4",
                    parent_game=974,
                    entity_class="remake",
                    first_release_date=1_679_616_000,
                )
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q112231148", "生化危机4 重制版", "video game"),
                requested_language="zh-Hans",
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q112231148",
                        titles=("生化危机4 重制版", "Resident Evil 4"),
                        year=2023,
                        igdb_game_ids=("132181",),
                    ),
                ),
            )
        ),
    ).resolve(_request(language="zh-Hans"))

    assert len(result.data.matches) == 1
    match = result.data.matches[0]
    assert match.match_classification == "strong_match"
    assert match.match_reason_codes == ("exact_shared_igdb_identifier",)
    assert match.hard_conflict_reason_codes == ()
    assert match.relation_notes == (
        "IGDB references a related provider record that is not present in this "
        "response.",
    )


@_async_test
async def test_parent_game_context_still_blocks_title_and_year_only_edge() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    132181,
                    "Resident Evil 4",
                    parent_game=974,
                    entity_class="remake",
                    first_release_date=1_679_616_000,
                )
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q112231148", "生化危机4 重制版", "video game"),
                requested_language="zh-Hans",
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q112231148",
                        titles=("生化危机4 重制版", "Resident Evil 4"),
                        year=2023,
                    ),
                ),
            )
        ),
    ).resolve(_request(language="zh-Hans"))

    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        match.hard_conflict_reason_codes == ("provider_relation_distinct_work",)
        for match in result.data.matches
    )


@_async_test
async def test_exact_reverse_igdb_id_does_not_override_version_title_context() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    102,
                    "Lantern Edition",
                    version_title="Gold Edition",
                )
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "Lantern Edition", "video game"),
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q101",
                        titles=("Lantern Edition",),
                        igdb_game_ids=("102",),
                    ),
                ),
            )
        ),
    ).resolve(_request())

    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        match.hard_conflict_reason_codes == ("provider_relation_distinct_work",)
        for match in result.data.matches
    )


@_async_test
async def test_multiple_reverse_igdb_ids_remain_unresolved() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(101, "First Work"),
                _igdb_candidate(102, "Second Work"),
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "Provider Work", "video game"),
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q101",
                        titles=("Provider Work",),
                        igdb_game_ids=("101", "102"),
                    ),
                ),
            )
        ),
    ).resolve(_request())

    assert len(result.data.matches) == 3
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        "multiple_igdb_identifiers_on_wikidata" in match.ambiguity_reason_codes
        for match in result.data.matches
    )
    assert all(
        "One Wikidata record links multiple IGDB game IDs; "
        "a unique game or edition match has not been verified." in match.ambiguity_notes
        for match in result.data.matches
    )


@_async_test
async def test_enriched_title_and_year_create_only_unique_composite_edge() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    101,
                    "Resident Evil 4",
                    entity_class="remake",
                    first_release_date=1_679_616_000,
                ),
                _igdb_candidate(
                    102,
                    "Resident Evil 4",
                    first_release_date=1_105_401_600,
                ),
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "生化危机4 重制版", None),
                requested_language="zh-Hans",
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q101",
                        titles=("生化危机4 重制版", "Resident Evil 4"),
                        year=2023,
                    ),
                ),
            )
        ),
    ).resolve(_request(language="zh-Hans"))

    combined = [
        match for match in result.data.matches if len(match.member_record_ids) == 2
    ]
    assert len(combined) == 1
    assert combined[0].match_classification == "possible_match"
    assert combined[0].match_reason_codes == (
        "unique_exact_title_or_alias_and_release_year",
    )
    wikidata_record = next(
        record
        for record in result.data.provider_records
        if record.provider == "wikidata"
    )
    assert wikidata_record.first_release_year == 2023
    assert wikidata_record.entity_class == "video game"
    assert wikidata_record.game_likeness == "likely_game"
    assert wikidata_record.game_likeness_reason_code == (
        "wikidata_instance_of_video_game"
    )
    assert "Resident Evil 4" in wikidata_record.aliases
    original_igdb_record = next(
        record
        for record in result.data.provider_records
        if record.provider == "igdb" and record.provider_record_id == 102
    )
    original = next(
        match
        for match in result.data.matches
        if match.member_record_ids == (original_igdb_record.record_id,)
    )
    assert original.match_classification == "single_source"


@_async_test
async def test_exact_title_with_conflicting_precise_years_does_not_merge() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    101, "Resident Evil 4", first_release_date=1_679_616_000
                )
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "Resident Evil 4", "video game"),
                match_enrichments=(
                    _wikidata_enrichment(
                        "Q101", titles=("Resident Evil 4",), year=2005
                    ),
                ),
            )
        ),
    ).resolve(_request())

    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "single_source" for match in result.data.matches
    )


@_async_test
async def test_exact_qid_cannot_override_provider_native_distinct_work_context() -> (
    None
):
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    102,
                    "Lantern Edition",
                    qid="Q101",
                    version_parent=101,
                )
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "Lantern Edition", "video game")
            )
        ),
    ).resolve(_request())
    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        "provider_relation_distinct_work" in match.hard_conflict_reason_codes
        for match in result.data.matches
    )


@_async_test
async def test_exact_qid_alone_cannot_override_parent_game_context() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(
                    102,
                    "Lantern Remake",
                    qid="Q101",
                    parent_game=101,
                    entity_class="remake",
                )
            )
        ),
        _FakeWikidataService(
            _wikidata_result(
                _wikidata_candidate("Q101", "Lantern Remake", "video game")
            )
        ),
    ).resolve(_request())

    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        match.hard_conflict_reason_codes == ("provider_relation_distinct_work",)
        for match in result.data.matches
    )


@_async_test
async def test_unique_title_or_alias_is_possible_never_strong() -> None:
    service = _service(
        _FakeIgdbService(
            _igdb_result(_igdb_candidate(101, "Lantern Edition", aliases=("Lantern",)))
        ),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        ),
    )
    result = await service.resolve(_request())
    assert [match.match_classification for match in result.data.matches] == [
        "possible_match"
    ]
    assert result.data.matches[0].match_reason_codes == ("unique_exact_title_or_alias",)


@_async_test
async def test_one_to_many_title_edge_never_silently_merges() -> None:
    service = _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(101, "Lantern"),
                _igdb_candidate(102, "Lantern"),
            )
        ),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        ),
    )
    result = await service.resolve(_request())
    assert len(result.data.matches) == 3
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        not match.capabilities.identity_selectable for match in result.data.matches
    )
    assert all(
        "one_to_many_title_ambiguity" in match.ambiguity_reason_codes
        for match in result.data.matches
    )
    referenced = [
        record_id
        for match in result.data.matches
        for record_id in match.member_record_ids
    ]
    assert len(referenced) == len(set(referenced)) == 3


@_async_test
async def test_likely_game_non_game_conflict_keeps_both_original_records() -> None:
    service = _service(
        _FakeIgdbService(_igdb_result(_igdb_candidate(101, "Lantern"))),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "2026 film"))
        ),
    )
    result = await service.resolve(_request())
    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "unresolved" for match in result.data.matches
    )
    assert all(
        "hard_entity_kind_conflict" in match.hard_conflict_reason_codes
        for match in result.data.matches
    )


@_async_test
async def test_single_source_capability_truth_table() -> None:
    igdb_only = await _service(
        _FakeIgdbService(_igdb_result(_igdb_candidate(101, "Lantern"))),
        _FakeWikidataService(_wikidata_result()),
    ).resolve(_request())
    igdb_match = igdb_only.data.matches[0]
    assert igdb_match.capabilities.identity_selectable is True
    assert igdb_match.capabilities.runtime_report_supported is True
    assert igdb_match.capabilities.report_generation_ready is False

    wikidata_game = await _service(
        _FakeIgdbService(_igdb_result()),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        ),
    ).resolve(_request())
    wikidata_match = wikidata_game.data.matches[0]
    assert wikidata_match.capabilities.identity_selectable is True
    assert wikidata_match.capabilities.runtime_report_supported is True
    assert wikidata_match.capabilities.runtime_report_reason_code == (
        "current_wikidata_profile_report_on_primary_route"
    )

    wikidata_uncertain = await _service(
        _FakeIgdbService(_igdb_result()),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", None))
        ),
    ).resolve(_request())
    assert wikidata_uncertain.data.matches[0].capabilities.identity_selectable is False

    wikidata_non_game = await _service(
        _FakeIgdbService(_igdb_result()),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "novel"))
        ),
    ).resolve(_request())
    assert wikidata_non_game.data.matches[0].game_likeness == "likely_non_game"
    assert wikidata_non_game.data.matches[0].capabilities.identity_selectable is False


@_async_test
async def test_related_igdb_records_stay_distinct_and_publish_relation_edge() -> None:
    result = await _service(
        _FakeIgdbService(
            _igdb_result(
                _igdb_candidate(101, "Lantern"),
                _igdb_candidate(102, "Lantern Edition", version_parent=101),
            )
        ),
        _FakeWikidataService(_wikidata_result()),
    ).resolve(_request())
    assert len(result.data.matches) == 2
    assert all(
        match.match_classification == "single_source" for match in result.data.matches
    )
    assert len(result.data.relations) == 1
    relation = result.data.relations[0]
    assert relation.relation_classification == "related_but_distinct"
    assert relation.reason_codes == ("igdb_version_parent",)


@_async_test
async def test_parent_game_edges_cover_related_entity_classes_without_merging() -> None:
    for offset, entity_class in enumerate(
        ("DLC", "version/edition", "remake", "remaster"), start=1
    ):
        result = await _service(
            _FakeIgdbService(
                _igdb_result(
                    _igdb_candidate(101, "Lantern"),
                    _igdb_candidate(
                        101 + offset,
                        f"Lantern {entity_class}",
                        parent_game=101,
                        entity_class=entity_class,
                    ),
                )
            ),
            _FakeWikidataService(_wikidata_result()),
        ).resolve(_request())
        assert len(result.data.matches) == 2
        assert all(
            match.match_classification == "single_source"
            for match in result.data.matches
        )
        assert result.data.relations[0].reason_codes == ("igdb_parent_game",)


@_async_test
async def test_partial_provider_failure_retains_valid_other_provider() -> None:
    result = await _service(
        _FakeIgdbService(
            error=IdentityServiceError(
                "identity_configuration",
                "synthetic private detail",
                503,
            )
        ),
        _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        ),
    ).resolve(_request())
    assert [status.status for status in result.data.provider_statuses] == [
        "completed",
        "unavailable",
    ]
    assert len(result.data.provider_records) == 1
    assert result.data.matches[0].capabilities.identity_selectable is True
    assert {warning.category for warning in result.warnings} == {
        "identity_partial",
        "identity_provider_unavailable_count",
    }
    assert "synthetic private detail" not in result.data.model_dump_json()


@_async_test
async def test_both_failed_returns_valid_empty_data_not_global_error() -> None:
    result = await _service(
        _FakeIgdbService(
            error=IdentityServiceError("identity_upstream", "private", 503)
        ),
        _FakeWikidataService(
            error=WikidataIdentityServiceError("identity_timeout", "private", 503)
        ),
    ).resolve(_request())
    assert result.data.provider_records == ()
    assert result.data.matches == ()
    assert [status.status for status in result.data.provider_statuses] == [
        "failed",
        "failed",
    ]
    assert [warning.category for warning in result.warnings] == [
        "identity_provider_failure_count"
    ]


@_async_test
async def test_empty_busy_and_upstream_states_are_terminal_without_retry() -> None:
    empty_igdb = _FakeIgdbService(_igdb_result())
    empty_wikidata = _FakeWikidataService(_wikidata_result())
    empty = await _service(empty_igdb, empty_wikidata).resolve(_request())
    assert [status.status for status in empty.data.provider_statuses] == [
        "empty",
        "empty",
    ]
    assert [status.message for status in empty.data.provider_statuses] == [
        "Wikidata returned no bounded identity records.",
        "IGDB returned no bounded identity records.",
    ]
    assert [warning.category for warning in empty.warnings] == ["identity_no_matches"]
    assert empty_igdb.calls == empty_wikidata.calls == 1

    for category in ("identity_busy", "identity_upstream"):
        igdb = _FakeIgdbService(
            error=IdentityServiceError(cast(Any, category), "private", 503)
        )
        wikidata = _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        )
        partial = await _service(igdb, wikidata).resolve(_request())
        assert partial.data.provider_statuses[1].status == "failed"
        assert partial.data.provider_statuses[1].error_category == category
        assert len(partial.data.provider_records) == 1
        assert igdb.calls == wikidata.calls == 1


def test_aggregate_projects_only_fixed_igdb_service_recovery_messages() -> None:
    safe_cases = (
        (
            "identity_upstream",
            "IGDB could not obtain a trusted upstream token issuance response. No "
            "retry was attempted. Restart the backend process before another lookup. "
            "Restart does not prove that an uncertain upstream token was revoked or "
            "expired.",
        ),
        (
            "identity_authentication",
            "The identity provider rejected the backend authentication request.",
        ),
        (
            "identity_cleanup_uncertain",
            "Game identity lookup is disabled because token issuance or cleanup could "
            "not be confirmed safely. Restart the backend process before another "
            "lookup. Restart does not prove that an uncertain upstream token was "
            "revoked or expired.",
        ),
    )
    for category, message in safe_cases:
        result = asyncio.run(
            _service(
                _FakeIgdbService(
                    error=IdentityServiceError(cast(Any, category), message, 503)
                ),
                _FakeWikidataService(_wikidata_result()),
            ).resolve(_request())
        )
        igdb_status = result.data.provider_statuses[1]
        assert igdb_status.message == f"IGDB: {message}"
        assert "Igdb" not in (igdb_status.message or "")
        assert "private" not in (igdb_status.message or "")

    private = asyncio.run(
        _service(
            _FakeIgdbService(
                error=IdentityServiceError(
                    "identity_upstream",
                    "synthetic private transport https://private.invalid proxy detail",
                    503,
                )
            ),
            _FakeWikidataService(_wikidata_result()),
        ).resolve(_request())
    )
    private_message = private.data.provider_statuses[1].message or ""
    assert private_message == "IGDB could not complete the bounded identity request."
    assert "private" not in private_message
    assert "https://" not in private_message
    assert "proxy" not in private_message


def _terminal_status(
    provider: Literal["wikidata", "igdb"],
    status: Literal["completed", "empty", "unavailable", "failed", "canceled"],
    *,
    record_count: int = 0,
) -> ProviderTerminalStatus:
    return ProviderTerminalStatus(
        provider=provider,
        status=status,
        record_count=record_count,
        warning_categories=(),
        error_category=(
            None
            if status in {"completed", "empty"}
            else "identity_configuration"
            if status == "unavailable"
            else "identity_upstream"
        ),
        message="Synthetic bounded status.",
    )


@pytest.mark.parametrize(
    ("statuses", "match_count", "expected"),
    [
        (("empty", "empty"), 0, ("identity_no_matches",)),
        (
            ("empty", "failed"),
            0,
            ("identity_no_matches", "identity_provider_failure_count"),
        ),
        (
            ("completed", "failed"),
            0,
            (
                "identity_no_matches",
                "identity_partial",
                "identity_provider_failure_count",
            ),
        ),
        (("failed", "failed"), 0, ("identity_provider_failure_count",)),
        (
            ("failed", "unavailable"),
            0,
            (
                "identity_provider_failure_count",
                "identity_provider_unavailable_count",
            ),
        ),
        (
            ("completed", "failed"),
            1,
            ("identity_partial", "identity_provider_failure_count"),
        ),
        (("completed", "completed"), 1, ()),
        (("canceled", "canceled"), 0, ("identity_provider_failure_count",)),
        (
            ("unavailable", "unavailable"),
            0,
            ("identity_provider_unavailable_count",),
        ),
    ],
)
def test_aggregate_warning_matrix_requires_a_truthful_terminal_result_for_no_match(
    statuses: tuple[str, str],
    match_count: int,
    expected: tuple[str, ...],
) -> None:
    first_count = 1 if statuses[0] == "completed" else 0
    second_count = 1 if statuses[1] == "completed" else 0
    projected = (
        _terminal_status(
            "wikidata",
            cast(Any, statuses[0]),
            record_count=first_count,
        ),
        _terminal_status(
            "igdb",
            cast(Any, statuses[1]),
            record_count=second_count,
        ),
    )
    assert (
        tuple(
            warning.category for warning in _aggregate_warnings(projected, match_count)
        )
        == expected
    )


def test_aggregate_deadline_publishes_timeout_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        igdb = _BlockingIgdb(asyncio.Event())
        wikidata = _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        )
        loop = asyncio.get_running_loop()
        clock = loop.time
        with monkeypatch.context() as local:
            # Advance the real aggregate wait only after the second leg starts.
            # A one-millisecond wall timer can fire during the preceding handoff.
            task = asyncio.create_task(_service(igdb, wikidata).resolve(_request()))
            try:
                await asyncio.wait_for(igdb.started.wait(), timeout=2)
                assert not task.done() and wikidata.calls == 1
                offset = AGGREGATE_OVERALL_TIMEOUT_SECONDS + 1
                local.setattr(loop, "time", lambda: clock() + offset)
                result = await asyncio.wait_for(task, timeout=2)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        assert result.data.provider_statuses[0].status == "completed"
        assert result.data.provider_statuses[1].status == "failed"
        assert result.data.provider_statuses[1].error_category == "identity_timeout"
        assert len(result.data.provider_records) == 1
        assert igdb.calls == wikidata.calls == 1
        assert igdb.canceled

    asyncio.run(run())


def test_aggregate_deadline_during_source_handoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        igdb = _BlockingIgdb(asyncio.Event())
        wikidata = _FakeWikidataService(
            _wikidata_result(_wikidata_candidate("Q101", "Lantern", "video game"))
        )
        loop = asyncio.get_running_loop()
        clock = loop.time
        offset = AGGREGATE_OVERALL_TIMEOUT_SECONDS + 1
        with monkeypatch.context() as local:
            # Expire between registering the aggregate timer and running its
            # children. The fast independent source still publishes its record.
            task = asyncio.create_task(_service(igdb, wikidata).resolve(_request()))
            loop.call_soon(local.setattr, loop, "time", lambda: clock() + offset)
            done, _ = await asyncio.wait({task}, timeout=offset + 2)
            assert task in done
            result = await task
        assert result.data.provider_statuses[0].status == "completed"
        assert result.data.provider_statuses[1].error_category == "identity_timeout"
        assert len(result.data.provider_records) == 1
        assert wikidata.calls == 1 and igdb.calls == 0

    asyncio.run(run())


@_async_test
async def test_mismatched_language_result_fails_closed() -> None:
    mismatched = WikidataIdentityServiceResult(
        data=WikidataIdentityResolveData(
            requested_language="zh-Hans",
            candidates=(),
            attribution=WikidataIdentityAttribution(),
        )
    )
    with pytest.raises(GameIdentityMatchServiceError) as exc_info:
        await _service(
            _FakeIgdbService(_igdb_result()),
            _FakeWikidataService(mismatched),
        ).resolve(_request())
    assert exc_info.value.category == "identity_response_invalid"


@_async_test
async def test_completion_order_does_not_change_exact_response_bytes() -> None:
    igdb_result = _igdb_result(_igdb_candidate(101, "Lantern", qid="Q101"))
    wikidata_result = _wikidata_result(
        _wikidata_candidate("Q101", "Lantern", "video game")
    )
    first = await _service(
        _FakeIgdbService(igdb_result, delay=0.01),
        _FakeWikidataService(wikidata_result, delay=0.0),
    ).resolve(_request())
    second = await _service(
        _FakeIgdbService(igdb_result, delay=0.0),
        _FakeWikidataService(wikidata_result, delay=0.01),
    ).resolve(_request())
    assert first.data.model_dump_json() == second.data.model_dump_json()
    assert first.data.metadata.agent_call_count == 0
    assert first.data.metadata.report_request_count == 0


class _BlockingIgdb(_FakeIgdbService):
    def __init__(self, event: asyncio.Event) -> None:
        super().__init__(result=_igdb_result(_igdb_candidate(101, "Lantern")))
        self.event = event
        self.started = asyncio.Event()
        self.canceled = False

    async def resolve(self, _request: object) -> IdentityServiceResult:
        self.calls += 1
        self.started.set()
        try:
            await self.event.wait()
        except asyncio.CancelledError:
            self.canceled = True
            raise
        assert self.result is not None
        return self.result


class _BlockingWikidata(_FakeWikidataService):
    def __init__(self, event: asyncio.Event) -> None:
        super().__init__(result=_wikidata_result())
        self.event = event
        self.started = asyncio.Event()
        self.canceled = False

    async def resolve_for_matching(
        self, _request: object
    ) -> WikidataIdentityServiceResult:
        self.calls += 1
        self.started.set()
        try:
            await self.event.wait()
        except asyncio.CancelledError:
            self.canceled = True
            raise
        assert self.result is not None
        return self.result


@_async_test
async def test_aggregate_guard_rejects_overlap_and_calls_each_provider_once() -> None:
    event = asyncio.Event()
    igdb = _BlockingIgdb(event)
    wikidata = _BlockingWikidata(event)
    service = _service(igdb, wikidata)
    first = asyncio.create_task(service.resolve(_request()))
    await asyncio.gather(igdb.started.wait(), wikidata.started.wait())
    with pytest.raises(GameIdentityMatchServiceError) as exc_info:
        await service.resolve(_request())
    assert exc_info.value.category == "identity_busy"
    event.set()
    await first
    assert igdb.calls == wikidata.calls == 1


@_async_test
async def test_outer_cancellation_cancels_and_awaits_both_children() -> None:
    event = asyncio.Event()
    igdb = _BlockingIgdb(event)
    wikidata = _BlockingWikidata(event)
    task = asyncio.create_task(_service(igdb, wikidata).resolve(_request()))
    await asyncio.gather(igdb.started.wait(), wikidata.started.wait())
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert igdb.canceled is True
    assert wikidata.canceled is True
