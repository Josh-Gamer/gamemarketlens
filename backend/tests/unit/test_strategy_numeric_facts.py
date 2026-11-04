"""Numeric meaning survives reordering; forged bindings fail closed offline."""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_inputs import (
    StrategySourceGrant,
    build_bundle,
)
from game_market_intel.research_reports.strategy_numeric_facts import (
    LANGUAGES,
    NumericCatalog,
    NumericFact,
    NumericLanguage,
    NumericTemplate,
    NumericWordingProof,
    SubjectName,
)
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
    validate_numeric_catalog,
)
from tools.verification.publication_fixtures import canonical
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_competition_bundle import bundle as competitive
    from test_joint_game_evidence import scope
    from test_strategy_core import NOW
    from test_strategy_core import bundle as original
else:
    from tests.unit.test_competition_bundle import bundle as competitive
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_core import bundle as original


def price() -> NumericFact:
    return NumericFact(
        subject_id="celeste",
        subject_title="Celeste",
        evidence_id="e-price",
        evidence_sha256="a" * 64,
        meaning="price",
        value=Decimal("10.00"),
        unit="USD",
        observed_at=NOW,
        scope="Windows / US / Steam",
        qualification="snapshot_not_availability",
    )


def template(text: str) -> NumericTemplate:
    return NumericTemplate(en=text, zh_cn=text, zh_tw=text)


def test_reorder_changes_neither_subject_nor_currency() -> None:
    first = price()
    second = NumericFact.model_validate(
        {
            **first.model_dump(),
            "subject_id": "hollow-knight",
            "subject_title": "Hollow Knight",
            "evidence_id": "e-other-price",
            "value": Decimal("20"),
            "unit": "EUR",
        }
    )
    catalog = NumericCatalog(facts=(first, second))
    wording = NumericTemplate(
        en=f"{first.marker}; compared with {second.marker}.",
        zh_cn=f"相比{second.marker}，这里的快照为{first.marker}。",
        zh_tw=f"相比{second.marker}，此處的快照為{first.marker}。",
    )
    proof = NumericWordingProof.bind(wording, catalog)
    rendered = {locale: wording.render(catalog, locale) for locale in LANGUAGES}
    proof.validate_rendered(catalog, rendered)
    assert "Celeste · observed price: USD 10.00" in rendered["en"]
    assert "Hollow Knight（" in rendered["zh-CN"]
    assert "观察价格 EUR 20" in rendered["zh-CN"]
    assert rendered["zh-CN"].index("Hollow Knight") < rendered["zh-CN"].index("Celeste")
    assert NumericWordingProof.model_validate_json(proof.model_dump_json()) == proof
    assert NumericCatalog.model_validate_json(catalog.model_dump_json()) == catalog


def test_inline_value_preserves_sentence_meaning_without_repeated_labels() -> None:
    fact = price()
    catalog = NumericCatalog(facts=(fact,))
    wording = NumericTemplate(
        en=f"Celeste's observed price is {fact.marker}.",
        zh_cn=f"Celeste 的观察价格为{fact.marker}。",
        zh_tw=f"Celeste 的觀察價格為{fact.marker}。",
    )
    proof = NumericWordingProof.bind(wording, catalog)
    expected = {
        "en": "Celeste's observed price is USD 10.00.",
        "zh-CN": "Celeste 的观察价格为USD 10.00。",
        "zh-TW": "Celeste 的觀察價格為USD 10.00。",
    }
    for language in LANGUAGES:
        assert wording.render(catalog, language, detailed=False) == expected[language]
    # Display-only shortening does not change validation or its saved binding.
    proof.validate_rendered(
        catalog, {language: wording.render(catalog, language) for language in LANGUAGES}
    )
    assert catalog.facts == (fact,)
    assert "Windows / US / Steam" in fact.read("en")
    standalone = NumericTemplate(
        en=fact.marker + ".", zh_cn=fact.marker + "。", zh_tw=fact.marker + "。"
    )
    for language in LANGUAGES:
        compact = standalone.render(catalog, language, detailed=False)
        assert "Celeste" in compact and "USD 10.00" in compact
        assert " · " in compact


@pytest.mark.parametrize("separator", [". ", "。", "; ", "；", "! ", "？"])
def test_trailing_numeric_group_keeps_labels_after_unrelated_prose(
    separator: str,
) -> None:
    first = price()
    second = NumericFact.model_validate(
        {**first.model_dump(), "meaning": "regular_price", "value": Decimal("20")}
    )
    catalog = NumericCatalog(facts=(first, second))
    wording = template(f"Saved conclusion{separator}{first.marker} {second.marker}")
    before = catalog.model_dump_json()
    proof = NumericWordingProof.bind(wording, catalog)
    for language in LANGUAGES:
        rendered = wording.render(catalog, language, detailed=False)
        assert rendered == (
            f"Saved conclusion{separator}"
            + first.read(language, detailed=False)
            + " "
            + second.read(language, detailed=False)
        )
    # Existing stored proof/values stay exact; only reader shortening changes.
    proof.validate_rendered(
        catalog, {language: wording.render(catalog, language) for language in LANGUAGES}
    )
    assert catalog.model_dump_json() == before


def test_inline_label_after_a_sentence_boundary_is_not_duplicated() -> None:
    fact = price()
    catalog = NumericCatalog(facts=(fact,))
    wording = NumericTemplate(
        en=f"Saved conclusion. The observed price is {fact.marker}.",
        zh_cn=f"已保存结论。观察价格为{fact.marker}。",
        zh_tw=f"已儲存結論。觀察價格為{fact.marker}。",
    )
    for language in LANGUAGES:
        rendered = wording.render(catalog, language, detailed=False)
        assert "USD 10.00" in rendered and "Celeste" not in rendered


def test_bound_observation_count_preserves_equivalent_calendar_dates() -> None:
    fact = NumericFact.model_validate(
        {
            **price().model_dump(),
            "meaning": "observations",
            "value": Decimal(22),
            "unit": "count",
            "window_start": NOW - timedelta(days=31),
            "window_end": NOW,
            "qualification": "events_not_days",
        }
    )
    catalog = NumericCatalog(facts=(fact,))
    wording = template(fact.marker)
    en = wording.render(catalog, "en")
    cn = wording.render(catalog, "zh-CN")
    tw = wording.render(catalog, "zh-TW")
    assert "observations: 22" in en and "2026-10-05" in en
    assert "2026年10月5日" in cn and "观测数 22" in cn
    assert "觀測數 22" in tw
    assert en.index("22") < en.index("2026-09-04")
    assert cn.index("2026年9月4日") < cn.index("22")
    NumericWordingProof.bind(wording, catalog).validate_rendered(
        catalog, {"en": en, "zh-CN": cn, "zh-TW": tw}
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("USD 10.00", "USD 11.00"),
        ("USD 10.00", "EUR 10.00"),
        ("Celeste", "Hollow Knight"),
        ("observed price", "regular price"),
        ("2026-10-05", "2026-10-06"),
        ("Windows / US", "Windows / GB"),
        ("not continuous availability", "continuous availability"),
    ],
)
def test_reader_cannot_change_bound_meaning(before: str, after: str) -> None:
    catalog = NumericCatalog(facts=(price(),))
    wording = template(price().marker)
    rendered = {locale: wording.render(catalog, locale) for locale in LANGUAGES}
    proof = NumericWordingProof.bind(wording, catalog)
    assert before in rendered["en"]
    rendered["en"] = rendered["en"].replace(before, after)
    with pytest.raises(ValueError, match="bound semantic fact"):
        proof.validate_rendered(catalog, rendered)


@pytest.mark.parametrize(
    "replacement",
    ["23", "二十三", "", "[[N:n-" + "f" * 24 + "]]", price().marker * 2],
)
def test_each_language_keeps_exact_reference_multiplicity(replacement: str) -> None:
    catalog = NumericCatalog(facts=(price(),))
    wording = NumericTemplate(
        en=price().marker, zh_cn=replacement or "省略", zh_tw=price().marker
    )
    with pytest.raises(ValueError):
        NumericWordingProof.bind(wording, catalog)


@pytest.mark.parametrize(
    "literal", ["22 observations", "２２次观察", "USD 10", "[[N:bad]]"]
)
def test_unbound_values_and_malformed_references_are_not_published(
    literal: str,
) -> None:
    with pytest.raises(ValueError):
        NumericWordingProof.bind(template(literal), NumericCatalog(facts=()))


def test_ordinary_chinese_words_are_not_numeric_facts() -> None:
    wording = NumericTemplate(
        en="This is a limited inference.",
        zh_cn="这只是一项有限判断，一般不宜外推。",
        zh_tw="這只是一項有限判斷，一般不宜外推。",
    )
    catalog = NumericCatalog(facts=())
    assert wording.render(catalog, "zh-CN") == wording.zh_cn


def test_valid_calendar_and_critic_display_keep_original_precision() -> None:
    data = price().model_dump()
    calendar = NumericFact.model_validate(
        {
            **data,
            "meaning": "release_date",
            "value": date(2026, 10, 16),
            "unit": "calendar_date",
            "qualification": "source_release_date",
        }
    )
    assert "2026-10-16" in calendar.read("en")
    assert "2026年10月16日" in calendar.read("zh-CN")
    critic = NumericFact.model_validate(
        {
            **data,
            "meaning": "top_critic_average",
            "value": Decimal("89.45945945945"),
            "unit": "score_100",
            "qualification": "critic_denominator_unknown",
        }
    )
    assert "89.46 / 100" in critic.read("en")
    assert critic.value == Decimal("89.45945945945")
    assert "denominator unknown" in critic.read("en")


@pytest.mark.parametrize(
    "changes",
    [
        {"value": Decimal("NaN")},
        {"value": Decimal("Infinity")},
        {"value": Decimal("1e-100000")},
        {"value": Decimal("-1")},
        {"unit": "dollars"},
        {"meaning": "reviews", "value": Decimal("1.5"), "unit": "count"},
        {"meaning": "top_critic_average", "unit": "score_100", "value": Decimal(101)},
        {"meaning": "release_date", "unit": "calendar_date", "value": "2026-02-30"},
        {"window_start": NOW},
        {"window_start": NOW, "window_end": NOW - timedelta(seconds=1)},
        {"window_start": NOW, "window_end": NOW + timedelta(seconds=1)},
    ],
)
def test_invalid_typed_fact_is_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        NumericFact.model_validate({**price().model_dump(), **changes})


def test_catalog_rebuild_checks_more_than_unchanged_source_hash() -> None:
    source = original()
    catalog = build_numeric_catalog(source, now=NOW)
    before = source.model_dump_json()
    validate_numeric_catalog(catalog, source, now=NOW)
    for field, value in (
        ("value", Decimal("999")),
        ("unit", "EUR"),
        ("subject_title", "Different game"),
        ("meaning", "minimum_price"),
        ("observed_at", NOW - timedelta(seconds=1)),
        ("qualification", "reported_playtime"),
    ):
        data = catalog.model_dump()
        data["facts"][0][field] = value
        forged = NumericCatalog.model_validate(data)
        assert forged.facts[0].evidence_sha256 == catalog.facts[0].evidence_sha256
        with pytest.raises(ValueError, match="exact retained source"):
            validate_numeric_catalog(forged, source, now=NOW)
    assert source.model_dump_json() == before


def test_permission_custody_and_bypassed_metric_validation_remain_hard_stops() -> None:
    source = competitive(model=False)
    catalog = build_numeric_catalog(source, now=NOW)
    assert all(row.evidence_id != "e-history-subject-0" for row in catalog.facts)
    with pytest.raises(ValueError, match="retention"):
        build_numeric_catalog(source, now=NOW + timedelta(days=1))
    with pytest.raises(ValueError, match="future"):
        build_numeric_catalog(source, now=NOW - timedelta(seconds=1))
    base = original()
    forged = base.model_copy(
        update={
            "metrics": (base.metrics[0].model_copy(update={"value": Decimal(999)}),)
        }
    )
    with pytest.raises(ValueError, match="differs"):
        build_numeric_catalog(forged, now=NOW)


def test_history_count_missingness_extrema_and_window_share_exact_source() -> None:
    source = competitive()
    catalog = build_numeric_catalog(source, now=NOW)
    rows = {row.meaning: row for row in catalog.facts if row.window_start is not None}
    assert {key: row.value for key, row in rows.items()} == {
        "observations": Decimal(4),
        "missing_observations": Decimal(1),
        "minimum_price": Decimal(0),
        "maximum_price": Decimal(30),
    }
    for row in rows.values():
        assert row.subject_id == "subject-0"
        assert row.window_start == NOW - timedelta(days=31)
        assert row.window_end == NOW
        assert row.evidence_id == "e-history-subject-0"
    assert rows["observations"].qualification == "events_not_days"
    assert rows["missing_observations"].qualification == "missing_not_zero"
    assert rows["minimum_price"].unit == "USD"


def test_all_missing_history_does_not_fabricate_zero_price() -> None:
    data = competitive().model_dump()
    for event in data["histories"][0]["snapshot"]["events"]:
        event["deal"] = None
    source = CompetitionBundle.model_validate(data)
    rows = [
        row
        for row in build_numeric_catalog(source, now=NOW).facts
        if row.window_start is not None
    ]
    assert {row.meaning for row in rows} == {"observations", "missing_observations"}
    assert all(row.value == 4 for row in rows)


def test_forbidden_and_missing_price_evidence_never_enters_catalog() -> None:
    assert build_numeric_catalog(original(prices=False), now=NOW).facts == ()
    data = original().model_dump()
    for row in data["evidence"]:
        row["model_allowed"] = False
    source = StrategyBundle.model_validate(data)
    assert build_numeric_catalog(source, now=NOW).facts == ()


def test_stored_proof_is_not_valid_for_a_different_catalog() -> None:
    catalog = NumericCatalog(facts=(price(),))
    wording = template(price().marker)
    proof = NumericWordingProof.bind(wording, catalog)
    changed = NumericCatalog(
        facts=(NumericFact.model_validate({**price().model_dump(), "unit": "EUR"}),)
    )
    rendered: dict[NumericLanguage, str] = {
        locale: wording.render(catalog, locale) for locale in LANGUAGES
    }
    with pytest.raises(ValueError, match="another catalog"):
        proof.validate_rendered(changed, rendered)


def critic_source() -> StrategyBundle:
    # Create fresh synthetic permission for this newly collected fixture. The
    # historical fixture's fixed September retention window is not renewed.
    at = datetime.now(UTC)
    with patch(
        "tests.unit.test_joint_source_matrix.scope",
        side_effect=lambda requested: scope(requested, at=at),
    ):
        raw = canonical("reader-boundaries")
    original_report = JointReportExport.model_validate_json(raw)
    observed = max(row.retrieved_at for row in original_report.report.source_records)
    request = request_for((raw,), observed)
    grants = tuple(
        StrategySourceGrant(
            stream=use.stream,
            original_use_version=use.version,
            authorization_reference="synthetic-critic-projection",
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            storage=True,
            synthetic=True,
            expires_at=observed + timedelta(hours=1),
        )
        for use in original_report.descriptor.scope.use_versions
    )
    return build_bundle(
        request,
        {original_report.report.report_id: raw},
        grants,
        now=observed,
    )


def test_original_critic_projection_preserves_precision_and_reader_rounding() -> None:
    source = critic_source()
    catalog = build_numeric_catalog(source, now=source.scope.as_of)
    critics: dict[str, NumericFact] = {
        row.meaning: row
        for row in catalog.facts
        if row.qualification == "critic_denominator_unknown"
    }
    assert {key: row.value for key, row in critics.items()} == {
        "top_critic_average": Decimal("92.86086956521739"),
        "all_numeric_review_average": Decimal("90.88088235294117"),
        "recommend_percent": Decimal("96.66666666666667"),
    }
    for key, display in (
        ("top_critic_average", "92.86 / 100"),
        ("all_numeric_review_average", "90.88 / 100"),
        ("recommend_percent", "96.67%"),
    ):
        row = critics[key]
        original_fact = next(
            evidence
            for evidence in source.evidence
            if evidence.evidence_id == row.evidence_id
        )
        assert row.evidence_sha256 == original_fact.content_sha256
        assert row.subject_id == original_fact.subject_id
        assert row.observed_at == original_fact.retrieved_at
        for language in LANGUAGES:
            assert display in row.read(language)
        assert "denominator unknown" in row.read("en")
    validate_numeric_catalog(catalog, source, now=source.scope.as_of)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("92.86086956521739", "unknown"),
        ("92.86086956521739", "101"),
        ("92.86086956521739", "NaN"),
        ("92.86086956521739", " 92.86086956521739"),
        ("Top Critic Average / 100", "Critics recommend percent"),
        ("denominator unknown", "all critics"),
    ],
)
def test_changed_known_critic_projection_fails_closed(before: str, after: str) -> None:
    source = critic_source()
    data = source.model_dump()
    row = next(
        evidence
        for evidence in data["evidence"]
        if evidence["locator"] == "/top_critic_average"
    )
    assert before in row["statement"]
    row["statement"] = row["statement"].replace(before, after)
    row["content_sha256"] = hashlib.sha256(row["statement"].encode()).hexdigest()
    changed = StrategyBundle.model_validate(data)
    with pytest.raises(ValueError):
        build_numeric_catalog(changed, now=changed.scope.as_of)


def test_critic_permission_and_unknown_numeric_narrative_do_not_grant_facts() -> None:
    source = critic_source()
    data = source.model_dump()
    for row in data["evidence"]:
        if row["source_url"].startswith("https://opencritic.com/game/"):
            row["model_allowed"] = False
    denied = StrategyBundle.model_validate(data)
    assert not any(
        row.qualification == "critic_denominator_unknown"
        for row in build_numeric_catalog(denied, now=denied.scope.as_of).facts
    )
    data = source.model_dump()
    for row in data["evidence"]:
        if row["locator"] in {
            "/top_critic_average",
            "/all_numeric_review_average",
            "/critics_recommend_percent",
        }:
            row["locator"] = "/unrecognized-narrative"
    unknown = StrategyBundle.model_validate(data)
    assert not any(
        row.qualification == "critic_denominator_unknown"
        for row in build_numeric_catalog(unknown, now=unknown.scope.as_of).facts
    )


def test_numeric_title_is_a_bound_identity_not_a_free_quantity() -> None:
    name = SubjectName(subject_id="celeste", title="Fictional Game 22")
    fact = NumericFact.model_validate(
        {**price().model_dump(), "subject_title": name.title}
    )
    catalog = NumericCatalog(facts=(fact,), subject_names=(name,))
    wording = NumericTemplate(
        en=f"{name.marker}: {fact.marker}.",
        zh_cn=f"{fact.marker}，对应作品为{name.marker}。",
        zh_tw=f"對應作品為{name.marker}，{fact.marker}。",
    )
    proof = NumericWordingProof.bind(wording, catalog)
    rendered = {locale: wording.render(catalog, locale) for locale in LANGUAGES}
    proof.validate_rendered(catalog, rendered)
    assert all("Fictional Game 22" in text for text in rendered.values())
    assert all("[[" not in text for text in rendered.values())
    assert name.title in wording.render(catalog, "en", detailed=False)
    changed = dict(rendered)
    changed["zh-CN"] = changed["zh-CN"].replace("Game 22", "Game 23")
    with pytest.raises(ValueError, match="bound semantic fact"):
        proof.validate_rendered(catalog, changed)
    for invalid in (
        name.title,
        name.marker + " 22 USD",
        name.marker.replace("[[S:", "[[N:"),
        price().marker.replace("[[N:", "[[S:"),
    ):
        with pytest.raises(ValueError):
            template(invalid).render(catalog, "en")


@pytest.mark.parametrize(
    "label", [" Bad", "Bad\nTitle", "Bad[[N:marker]]", "Bad\u202e22"]
)
def test_unsafe_subject_name_is_not_a_numeric_escape(label: str) -> None:
    with pytest.raises(ValueError, match="Unsafe subject name"):
        SubjectName(subject_id="game", title=label)


def test_name_catalog_is_recomputed_from_verified_scope() -> None:
    source = original()
    catalog = build_numeric_catalog(source, now=NOW)
    assert {row.subject_id: row.title for row in catalog.subject_names} == {
        subject.subject_id: subject.title for subject in source.scope.subjects
    }
    data = catalog.model_dump()
    data["subject_names"][0]["title"] = "Unrelated Game 23"
    with pytest.raises(ValueError, match="exact retained source"):
        validate_numeric_catalog(NumericCatalog.model_validate(data), source, now=NOW)


def release_source(
    statement: str, locator: str, *, allowed: bool = True
) -> StrategyBundle:
    data = original(prices=False).model_dump()
    row = data["evidence"][0]
    row.update(
        statement=statement,
        locator=locator,
        source_url="https://www.igdb.com/games/invented-release-fixture",
        nature="source_fact",
        reading_extent="retained_fact",
        time_basis="retrieved_snapshot",
        model_allowed=allowed,
        content_sha256=hashlib.sha256(statement.encode()).hexdigest(),
    )
    return StrategyBundle.model_validate(data)


@pytest.mark.parametrize(
    ("statement", "locator"),
    [
        (
            "IGDB reports the first release date as 2020-02-29 UTC.",
            "json:igdb_game_profile_source_v1#/first_release_date",
        ),
        ("1582934400", "/profile/first_release_date"),
    ],
)
def test_release_date_is_calendar_equivalent_with_exact_scope(
    statement: str, locator: str
) -> None:
    source = release_source(statement, locator)
    catalog = build_numeric_catalog(source, now=NOW)
    releases = [row for row in catalog.facts if row.meaning == "release_date"]
    assert len(releases) == 1
    fact = releases[0]
    assert fact.value == date(2020, 2, 29)
    assert fact.scope == "IGDB / first release"
    assert fact.observed_at == NOW
    assert fact.evidence_id == source.evidence[0].evidence_id
    wording = NumericTemplate(
        en=f"The source date is {fact.marker}.",
        zh_cn=f"{fact.marker}，这是来源记录的日期。",
        zh_tw=f"來源記錄的日期為{fact.marker}。",
    )
    rendered = {locale: wording.render(catalog, locale) for locale in LANGUAGES}
    assert "2020-02-29" in rendered["en"]
    assert "2020年2月29日" in rendered["zh-CN"]
    proof = NumericWordingProof.bind(wording, catalog)
    proof.validate_rendered(catalog, rendered)
    validate_numeric_catalog(catalog, source, now=NOW)
    rendered["zh-CN"] = rendered["zh-CN"].replace("2020年2月29日", "2020年3月1日")
    with pytest.raises(ValueError, match="bound semantic fact"):
        proof.validate_rendered(catalog, rendered)
    denied = release_source(statement, locator, allowed=False)
    assert not any(
        row.meaning == "release_date"
        for row in build_numeric_catalog(denied, now=NOW).facts
    )
    # A base-game date must not silently become the selected edition's date.
    contextual = release_source(statement, "/edition_base/" + locator)
    assert not any(
        row.meaning == "release_date"
        for row in build_numeric_catalog(contextual, now=NOW).facts
    )


@pytest.mark.parametrize(
    ("statement", "locator"),
    [
        (
            "IGDB reports the first release date as 2020-02-30 UTC.",
            "json:igdb_game_profile_source_v1#/first_release_date",
        ),
        (
            "IGDB reports the first release date as 20200229 UTC.",
            "json:igdb_game_profile_source_v1#/first_release_date",
        ),
        ('"1582934400"', "/profile/first_release_date"),
        ("true", "/profile/first_release_date"),
        ("1e999", "/profile/first_release_date"),
    ],
)
def test_malformed_release_projection_is_not_guessed(
    statement: str, locator: str
) -> None:
    with pytest.raises(ValueError):
        build_numeric_catalog(release_source(statement, locator), now=NOW)


@pytest.mark.parametrize(
    ("locator", "url"),
    [
        ("/summary", "https://www.igdb.com/games/fixture"),
        ("/storyline", "https://www.igdb.com/games/fixture"),
        ("/profile/summary", "https://www.igdb.com/games/fixture"),
        (
            "json:igdb_game_profile_source_v1#/summary",
            "https://www.igdb.com/games/fixture",
        ),
        (
            "json:igdb_game_profile_source_v1#/storyline",
            "https://www.igdb.com/games/fixture",
        ),
        ("/short_description", "https://store.steampowered.com/app/123/"),
        ("/about_text", "https://store.steampowered.com/app/123/"),
    ],
)
def test_dimensional_terms_bind_source_context_not_measured_quantities(
    locator: str, url: str
) -> None:
    source = release_source("A 2D adventure, not a 3D sequel.", locator)
    data = source.model_dump()
    data["evidence"][0]["source_url"] = url
    source = StrategyBundle.model_validate(data)
    before = source.model_dump_json()
    catalog = build_numeric_catalog(source, now=NOW)
    terms = [row for row in catalog.facts if row.meaning == "description_dimension"]
    assert [row.value for row in terms] == [Decimal(2), Decimal(3)]
    first, second = terms
    wording = NumericTemplate(
        en=f"Source wording: {first.marker}; contrasted with {second.marker}.",
        zh_cn=f"对比提及{second.marker}；来源用语为{first.marker}。",
        zh_tw=f"來源用語為{first.marker}；對比提及{second.marker}。",
    )
    rendered = {language: wording.render(catalog, language) for language in LANGUAGES}
    NumericWordingProof.bind(wording, catalog).validate_rendered(catalog, rendered)
    assert "description term: 2D" in rendered["en"]
    assert "not an independent classification" in rendered["en"]
    assert "描述用语 3D" in rendered["zh-CN"]
    assert "並非獨立分類結論" in rendered["zh-TW"]
    assert all(
        row.evidence_sha256 == source.evidence[0].content_sha256 for row in terms
    )
    assert all(row.subject_id == source.evidence[0].subject_id for row in terms)
    assert source.model_dump_json() == before
    validate_numeric_catalog(catalog, source, now=NOW)
    changed = dict(rendered)
    changed["zh-CN"] = changed["zh-CN"].replace("描述用语 3D", "描述用语 2D")
    with pytest.raises(ValueError, match="bound semantic fact"):
        NumericWordingProof.bind(wording, catalog).validate_rendered(catalog, changed)
    forged = catalog.model_dump()
    forged["facts"][0]["value"] = Decimal(3)
    forged["facts"] = (forged["facts"][0],)
    with pytest.raises(ValueError, match="exact retained source"):
        validate_numeric_catalog(NumericCatalog.model_validate(forged), source, now=NOW)


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("一款2D冒险，具有3d场景。", {Decimal(2), Decimal(3)}),
        ("2D and 2d", {Decimal(2)}),
        ("23D A2D 2DLC 12.3D 2.3D", set()),
        ("22 observations; $3; 3 hours; 2026.", set()),
    ],
)
def test_description_terms_do_not_extract_arbitrary_digits(
    statement: str, expected: set[Decimal]
) -> None:
    catalog = build_numeric_catalog(release_source(statement, "/summary"), now=NOW)
    assert {row.value for row in catalog.facts} == expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model_allowed", False),
        ("locator", "/unrecognized"),
        ("source_url", "https://www.igdb.com.evil.test/games/fixture"),
        ("nature", "testimony"),
    ],
)
def test_dimensional_copy_needs_exact_source_permission(
    field: str, value: object
) -> None:
    data = release_source("A 2D description.", "/summary").model_dump()
    data["evidence"][0][field] = value
    catalog = build_numeric_catalog(StrategyBundle.model_validate(data), now=NOW)
    assert catalog.facts == ()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("value", Decimal(4)),
        ("unit", "hours"),
        ("qualification", "reported_playtime"),
    ],
)
def test_dimensional_term_cannot_become_an_arbitrary_number(
    field: str, value: object
) -> None:
    catalog = build_numeric_catalog(
        release_source("A 2D description.", "/summary"), now=NOW
    )
    data = catalog.facts[0].model_dump()
    data[field] = value
    with pytest.raises(ValueError, match="source-term role"):
        NumericFact.model_validate(data)
