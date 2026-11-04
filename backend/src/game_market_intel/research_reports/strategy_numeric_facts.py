"""Typed numeric facts travel as indivisible references, not positional digits.

This is the new-generation protocol primitive. It does not change historical
Wording readers or enable a new provider stage. A caller must construct the
catalog from validated, permissioned evidence and independently rebind it when
reading a saved artifact. Free-language conclusions still need evidence review.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_events import EventCalendar
from game_market_intel.research_reports.strategy_play_context import PlayNumericContext
from game_market_intel.sources.itad_projection import Closed

type NumericLanguage = Literal["en", "zh-CN", "zh-TW"]
LANGUAGES: tuple[NumericLanguage, ...] = ("en", "zh-CN", "zh-TW")
type NumericMeaning = Literal[
    "price",
    "regular_price",
    "discount_percent",
    "observations",
    "missing_observations",
    "minimum_price",
    "maximum_price",
    "top_critic_average",
    "all_numeric_review_average",
    "recommend_percent",
    "reviews",
    "release_date",
    "duration_hours",
    "description_dimension",
    "news_publication_time",
    "news_occurrence_date",
    "news_planned_date",
    "news_updated_date",
    "estimated_copies_sold",
    "estimated_players",
    "estimated_owners",
    "estimated_average_playtime",
    "estimated_country_player_share",
    "offline_coop_player_ceiling",
    "offline_total_player_ceiling",
    "online_coop_player_ceiling",
    "online_total_player_ceiling",
]
type NumericQualification = Literal[
    "snapshot_not_availability",
    "events_not_days",
    "missing_not_zero",
    "extrema_not_continuous",
    "critic_denominator_unknown",
    "sample_not_population",
    "source_release_date",
    "reported_playtime",
    "source_term_only",
    "publication_not_occurrence",
    "reported_event_date",
    "planned_not_occurred",
    "reported_update_date",
    "gamalytic_estimate_unknown_coverage",
    "gamalytic_country_coverage_unknown",
    "igdb_platform_player_ceiling",
]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
_MARKER = re.compile(r"\[\[(?:N:(n-[0-9a-f]{24})|S:(s-[0-9a-f]{24}))\]\]")
# Unicode decimal matching preserves str.isdecimal(), using one bounded scan.
_UNBOUND_CHARACTER = re.compile(r"[\d\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
_LABELS: dict[NumericMeaning, tuple[str, str, str]] = {
    "price": ("observed price", "观察价格", "觀察價格"),
    "regular_price": ("regular price", "原价", "原價"),
    "discount_percent": ("discount", "折扣", "折扣"),
    "observations": ("observations", "观测数", "觀測數"),
    "missing_observations": ("missing observations", "缺失观测数", "缺失觀測數"),
    "minimum_price": ("observed minimum", "已观察最低价格", "已觀察最低價格"),
    "maximum_price": ("observed maximum", "已观察最高价格", "已觀察最高價格"),
    "top_critic_average": (
        "Top Critic Average",
        "顶级媒体平均评分",
        "頂級媒體平均評分",
    ),
    "all_numeric_review_average": (
        "all numeric critic review average",
        "全部数值媒体评分均值",
        "全部數值媒體評分均值",
    ),
    "recommend_percent": ("critics recommending", "媒体推荐比例", "媒體推薦比例"),
    "reviews": ("reviews", "评论数", "評論數"),
    "release_date": ("release date", "发行日期", "發行日期"),
    "duration_hours": ("playtime", "游玩时长", "遊玩時長"),
    "description_dimension": ("description term", "描述用语", "描述用語"),
    "news_publication_time": ("publication time", "发布时间", "發布時間"),
    "news_occurrence_date": (
        "reported event date",
        "来源所述事件日期",
        "來源所述事件日期",
    ),
    "news_planned_date": (
        "reported planned date",
        "来源所述计划日期",
        "來源所述計劃日期",
    ),
    "news_updated_date": (
        "reported update date",
        "来源所述更新日期",
        "來源所述更新日期",
    ),
    "estimated_copies_sold": ("estimated copies sold", "估计销量", "估計銷量"),
    "estimated_players": ("estimated players", "估计玩家数", "估計玩家數"),
    "estimated_owners": ("estimated owners", "估计拥有者数", "估計擁有者數"),
    "estimated_average_playtime": (
        "estimated average playtime",
        "估计平均游玩时长",
        "估計平均遊玩時長",
    ),
    "estimated_country_player_share": (
        "estimated player share by country",
        "估计玩家国家占比",
        "估計玩家國家占比",
    ),
    "offline_coop_player_ceiling": (
        "offline co-op ceiling",
        "离线合作人数上限",
        "離線合作人數上限",
    ),
    "offline_total_player_ceiling": (
        "offline total ceiling",
        "离线总人数上限",
        "離線總人數上限",
    ),
    "online_coop_player_ceiling": (
        "online co-op ceiling",
        "联网合作人数上限",
        "連線合作人數上限",
    ),
    "online_total_player_ceiling": (
        "online total ceiling",
        "联网总人数上限",
        "連線總人數上限",
    ),
}
_PLAY_CEILINGS = {
    "offline_coop_player_ceiling",
    "offline_total_player_ceiling",
    "online_coop_player_ceiling",
    "online_total_player_ceiling",
}
_SCORES = {"top_critic_average", "all_numeric_review_average"}
_PRICE = {"price", "regular_price", "minimum_price", "maximum_price"}
_COUNTS = {"observations", "missing_observations", "reviews"}
_COMMERCIAL_UNITS: dict[NumericMeaning, str] = {
    "estimated_copies_sold": "copies",
    "estimated_players": "players",
    "estimated_owners": "owners",
    "estimated_average_playtime": "hours",
    "estimated_country_player_share": "percent",
}
_NEWS_DATES: dict[NumericMeaning, NumericQualification] = {
    "news_publication_time": "publication_not_occurrence",
    "news_occurrence_date": "reported_event_date",
    "news_planned_date": "planned_not_occurred",
    "news_updated_date": "reported_update_date",
}
_QUALIFICATIONS: dict[NumericQualification, tuple[str, str, str]] = {
    "snapshot_not_availability": (
        "snapshot, not continuous availability",
        "单次快照，不代表持续可购",
        "單次快照，不代表持續可購",
    ),
    "events_not_days": (
        "change events, not daily availability",
        "价格变化记录，不代表每日可购",
        "價格變化紀錄，不代表每日可購",
    ),
    "missing_not_zero": (
        "unavailable prices, not zero prices",
        "价格缺失，不代表价格为零",
        "價格缺失，不代表價格為零",
    ),
    "extrema_not_continuous": (
        "observed extrema, not continuous coverage",
        "已观察极值，不代表连续覆盖",
        "已觀察極值，不代表連續覆蓋",
    ),
    "critic_denominator_unknown": (
        "mixed-platform aggregate; denominator unknown",
        "跨平台汇总；分母未知",
        "跨平台彙總；分母未知",
    ),
    "sample_not_population": (
        "retained sample, not the full population",
        "所留样本，不代表总体",
        "所留樣本，不代表總體",
    ),
    "source_release_date": (
        "source-stated release date",
        "来源记录的发行日期",
        "來源記錄的發行日期",
    ),
    "reported_playtime": (
        "reported playtime, not a population estimate",
        "所述游玩时长，不代表总体估计",
        "所述遊玩時長，不代表總體估計",
    ),
    "publication_not_occurrence": (
        "publisher timestamp, not event occurrence",
        "发布者时间戳，不代表事件发生时间",
        "發布者時間戳，不代表事件發生時間",
    ),
    "reported_event_date": (
        "source-stated event date; not independently confirmed; timezone unspecified",
        "来源所述事件日期，未经独立证实；时区未注明",
        "來源所述事件日期，未經獨立證實；時區未註明",
    ),
    "planned_not_occurred": (
        "source-stated plan, not proof of occurrence; timezone unspecified",
        "来源所述计划，不代表已经发生；时区未注明",
        "來源所述計劃，不代表已經發生；時區未註明",
    ),
    "reported_update_date": (
        "source-stated update date; not independently confirmed; timezone unspecified",
        "来源所述更新日期，未经独立证实；时区未注明",
        "來源所述更新日期，未經獨立證實；時區未註明",
    ),
    "source_term_only": (
        "term in source copy; read its context, not an independent classification",
        "来源文案中的用语；须结合原文理解，并非独立分类结论",
        "來源文案中的用語；須結合原文理解，並非獨立分類結論",
    ),
    "gamalytic_estimate_unknown_coverage": (
        "Gamalytic estimate; retrieval time, not provider as-of; geography unknown",
        "Gamalytic 估计；时间为采集时间，供应商基准时间及地域范围未知",
        "Gamalytic 估計；時間為採集時間，供應商基準時間及地域範圍未知",
    ),
    "gamalytic_country_coverage_unknown": (
        "Gamalytic player estimate; denominator and period unknown; "
        "bounded country list, not language demand",
        "Gamalytic 玩家估计；样本分母和统计期间未知；国家列表有限，不代表语言需求",
        "Gamalytic 玩家估計；樣本分母和統計期間未知；國家列表有限，不代表語言需求",
    ),
    "igdb_platform_player_ceiling": (
        "source-stated ceiling for the listed platform only; "
        "current service unverified",
        "来源所列平台的人数上限；当前服务状态未经验证",
        "來源所列平台的人數上限；目前服務狀態未經驗證",
    ),
}


def _digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def _index(language: NumericLanguage) -> int:
    return LANGUAGES.index(language)


def _day(value: date, language: NumericLanguage) -> str:
    if language == "en":
        return value.isoformat()
    return f"{value.year}年{value.month}月{value.day}日"


def _instant(value: datetime, language: NumericLanguage) -> str:
    return f"{_day(value.date(), language)} {value:%H:%M:%S} UTC"


def _calendar(value: EventCalendar, language: NumericLanguage) -> str:
    if language == "en":
        result = f"{value.year:04d}"
        if value.month is not None:
            result += f"-{value.month:02d}"
        if value.day is not None:
            result += f"-{value.day:02d}"
        return result
    result = f"{value.year}年"
    if value.month is not None:
        result += f"{value.month}月"
    if value.day is not None:
        result += f"{value.day}日"
    return result


class NumericFact(Closed):
    """Server-owned fact: subject, meaning, value, unit and time stay together."""

    subject_id: Identifier
    subject_title: str = Field(min_length=1, max_length=300)
    evidence_id: Identifier
    evidence_sha256: Digest
    meaning: NumericMeaning
    value: Decimal | date | datetime | EventCalendar
    unit: str = Field(min_length=1, max_length=16)
    observed_at: datetime
    window_start: datetime | None = None
    window_end: datetime | None = None
    scope: str = Field(min_length=1, max_length=200)
    qualification: NumericQualification
    country_code: str | None = Field(
        default=None, pattern=r"^[a-zA-Z]{2}$", exclude_if=lambda value: value is None
    )
    play_context: PlayNumericContext | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    _utc = field_validator("observed_at")(utc)

    @model_validator(mode="after")
    def semantic_shape(self) -> Self:
        play = self.meaning in _PLAY_CEILINGS
        if (self.play_context is not None) != play or (
            self.qualification == "igdb_platform_player_ceiling"
        ) != play:
            raise ValueError(
                "Player ceiling needs its exact context and qualification."
            )
        country = self.meaning == "estimated_country_player_share"
        if (self.country_code is not None) != country or (
            self.qualification == "gamalytic_country_coverage_unknown"
        ) != country:
            raise ValueError("Country estimate needs its exact code and qualification.")
        if (
            self.qualification == "gamalytic_estimate_unknown_coverage"
            and self.meaning not in _COMMERCIAL_UNITS
        ):
            raise ValueError("Commercial qualification needs a commercial meaning.")
        for value in (self.subject_title, self.scope):
            if (
                value != value.strip()
                or any(
                    ord(char) < 32
                    or 127 <= ord(char) <= 159
                    or "\u202a" <= char <= "\u202e"
                    or "\u2066" <= char <= "\u2069"
                    for char in value
                )
                or "[[" in value
            ):
                raise ValueError("Unsafe numeric fact label.")
        if (self.window_start is None) != (self.window_end is None):
            raise ValueError("A numeric window needs both endpoints.")
        if self.window_start is not None and self.window_end is not None:
            utc(self.window_start)
            utc(self.window_end)
            if not self.window_start <= self.window_end <= self.observed_at:
                raise ValueError("Numeric time window is reversed or future.")
        if self.meaning in _NEWS_DATES:
            if (
                self.qualification != _NEWS_DATES[self.meaning]
                or self.window_start is not None
            ):
                raise ValueError("News date meaning or qualification changed.")
            if self.meaning == "news_publication_time":
                if type(self.value) is not datetime or self.unit != "utc_timestamp":
                    raise ValueError(
                        "News publication requires its exact UTC timestamp."
                    )
                utc(self.value)
                if self.value > self.observed_at:
                    raise ValueError("News publication cannot follow retrieval.")
            elif (
                not isinstance(self.value, EventCalendar)
                or self.unit != "calendar_period"
            ):
                raise ValueError("News event dates preserve source calendar precision.")
            return self
        if self.meaning == "release_date":
            if type(self.value) is not date or self.unit != "calendar_date":
                raise ValueError("Release dates are dates, not observed counts.")
            return self
        commercial_unit = _COMMERCIAL_UNITS.get(self.meaning)
        limit = Decimal("1e15") if commercial_unit is not None else Decimal("1e12")
        if not isinstance(self.value, Decimal) or not (
            self.value.is_finite()
            and 0 <= self.value <= limit
            and len(self.value.as_tuple().digits) <= 40
            and isinstance(exponent := self.value.as_tuple().exponent, int)
            and -18 <= exponent <= 18
        ):
            raise ValueError("Numeric fact needs a finite nonnegative value.")
        if play:
            if (
                self.unit != "players"
                or not 0 < self.value <= 2_147_483_647
                or self.value != self.value.to_integral_value()
                or self.window_start is not None
            ):
                raise ValueError(
                    "Player ceiling must retain its positive integer unit."
                )
            return self
        if commercial_unit is not None:
            if (
                self.unit != commercial_unit
                or self.qualification
                != (
                    "gamalytic_country_coverage_unknown"
                    if country
                    else "gamalytic_estimate_unknown_coverage"
                )
                or (country and self.value > 100)
                or self.window_start is not None
            ):
                raise ValueError("Commercial estimate meaning, unit or scope changed.")
            return self
        if self.meaning in _PRICE:
            # Noncommercial price/count bounds remain unchanged.
            if re.fullmatch(r"[A-Z]{3}", self.unit) is None:
                raise ValueError("Price requires its exact currency.")
        elif self.meaning in _COUNTS:
            if self.unit != "count" or self.value != self.value.to_integral_value():
                raise ValueError("Counts need integer count units.")
        elif self.meaning in _SCORES:
            if self.unit != "score_100" or self.value > 100:
                raise ValueError("Critic average needs its original score scale.")
        elif self.meaning in {"discount_percent", "recommend_percent"}:
            if self.unit != "percent" or self.value > 100:
                raise ValueError("Percentage must keep its percent unit.")
        elif self.meaning == "description_dimension":
            if (
                self.unit != "dimension_term"
                or self.value not in {Decimal(2), Decimal(3)}
                or self.qualification != "source_term_only"
                or self.window_start is not None
            ):
                raise ValueError(
                    "Description dimensions retain their source-term role."
                )
        elif self.unit != "hours":
            raise ValueError("Playtime must keep its hour unit.")
        return self

    @property
    def reference(self) -> str:
        # The source identity, full precision and semantic meaning participate.
        return "n-" + _digest(self.model_dump(mode="json"))[:24]

    @property
    def marker(self) -> str:
        return f"[[N:{self.reference}]]"

    def read(
        self, language: NumericLanguage, *, detailed: bool = True, inline: bool = False
    ) -> str:
        label = _LABELS[self.meaning][_index(language)]
        if isinstance(self.value, EventCalendar):
            amount = _calendar(self.value, language)
        elif type(self.value) is datetime:
            amount = _instant(self.value, language)
        elif type(self.value) is date:
            amount = _day(self.value, language)
        else:
            assert isinstance(self.value, Decimal)
            precision = self.value
            if self.meaning in _SCORES | {
                "recommend_percent",
                "estimated_country_player_share",
            }:
                precision = precision.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            amount = format(precision, "f")
            if self.meaning in _PRICE:
                amount = f"{self.unit} {amount}"
            elif self.unit == "score_100":
                amount += " / 100"
            elif self.unit == "percent":
                amount += "%"
            elif self.unit == "hours":
                amount += (" hours", " 小时", " 小時")[_index(language)]
            elif self.unit == "dimension_term":
                amount = f"{int(precision)}D"
            if self.meaning in _COMMERCIAL_UNITS:
                suffix = {
                    "copies": (" copies (estimated)", " 份（估计）", " 份（估計）"),
                    "players": (
                        " players (estimated)",
                        " 位玩家（估计）",
                        " 位玩家（估計）",
                    ),
                    "owners": (
                        " owners (estimated)",
                        " 位拥有者（估计）",
                        " 位擁有者（估計）",
                    ),
                    "hours": (" (estimated)", "（估计）", "（估計）"),
                    "percent": (" (estimated)", "（估计）", "（估計）"),
                }
                amount += suffix[self.unit][_index(language)]
        if self.country_code is not None:
            label = f"{label} · {self.country_code}"
        if self.play_context is not None:
            label = f"{label} · {self.play_context.label(language)}"
            amount += (" players", " 人", " 人")[_index(language)]
        head = f"{self.subject_title} · {label}: {amount}"
        if not detailed:
            # Inline prose supplies the sentence; the reader exposes the full
            # immutable binding separately. Never repeat its subject/metric as
            # a label inside a natural sentence. Validation still uses full text.
            if inline and (
                self.country_code is not None or self.play_context is not None
            ):
                # Country/population and platform/mode remain attached in prose.
                return f"{label}: {amount}"
            return amount if inline else head
        timing = _instant(self.observed_at, language)
        if self.window_start is not None and self.window_end is not None:
            timing = (
                f"{_instant(self.window_start, language)}"
                f" – {_instant(self.window_end, language)}"
            )
        # Include the subject and scope inside the immutable expansion: a model
        # cannot detach a dollar amount from its currency, game or time window.
        qualification = _QUALIFICATIONS[self.qualification][_index(language)]
        if language == "en":
            return f"{head} ({self.scope}; {timing}; {qualification})"
        return (
            f"{self.subject_title}（{self.scope}；{timing}）："
            f"{label} {amount}；{qualification}"
        )


class SubjectName(Closed):
    """A verified title is an identity label, not a model-authored quantity."""

    subject_id: Identifier
    title: str = Field(min_length=1, max_length=300)

    @model_validator(mode="after")
    def safe_label(self) -> Self:
        if (
            self.title != self.title.strip()
            or "[[" in self.title
            or any(
                ord(char) < 32
                or 127 <= ord(char) <= 159
                or "\u202a" <= char <= "\u202e"
                or "\u2066" <= char <= "\u2069"
                for char in self.title
            )
        ):
            raise ValueError("Unsafe subject name.")
        return self

    @property
    def reference(self) -> str:
        return "s-" + _digest(self.model_dump(mode="json"))[:24]

    @property
    def marker(self) -> str:
        return f"[[S:{self.reference}]]"

    def read(self, language: NumericLanguage, *, detailed: bool = True) -> str:
        # Canonical titles remain exact in every language, including numerals.
        return self.title


class NumericCatalog(Closed):
    version: Literal[
        "semantic-numeric-catalog-v1",
        "semantic-numeric-catalog-v2",
        "semantic-numeric-catalog-v3",
        "semantic-numeric-catalog-v4",
    ] = "semantic-numeric-catalog-v1"
    # Existing 192 facts plus at most six profiles * 64 rows * four ceilings.
    facts: tuple[NumericFact, ...] = Field(max_length=192 + 6 * 64 * 4)
    subject_names: tuple[SubjectName, ...] = Field(default=(), max_length=6)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        play_count = sum(row.meaning in _PLAY_CEILINGS for row in self.facts)
        if len(self.facts) - play_count > 192:
            raise ValueError("Non-play numeric catalog exceeds its original boundary.")
        if play_count > 6 * 64 * 4:
            raise ValueError("Player ceilings exceed the bounded retained row count.")
        if play_count and self.version != "semantic-numeric-catalog-v4":
            raise ValueError("Player ceilings require their versioned catalog.")
        if self.version == "semantic-numeric-catalog-v1" and any(
            row.meaning in _NEWS_DATES for row in self.facts
        ):
            raise ValueError("News date facts require the versioned C catalog.")
        if self.version not in {
            "semantic-numeric-catalog-v3",
            "semantic-numeric-catalog-v4",
        } and any(row.meaning in _COMMERCIAL_UNITS for row in self.facts):
            raise ValueError("Commercial estimates require their versioned catalog.")
        if len({row.reference for row in self.facts}) != len(self.facts):
            raise ValueError("Duplicate numeric fact reference.")
        if len({row.subject_id for row in self.subject_names}) != len(
            self.subject_names
        ):
            raise ValueError("Duplicate subject name reference.")
        return self

    @property
    def sha256(self) -> str:
        return _digest(self.model_dump(mode="json"))

    def require_authority(
        self, *, evidence: dict[str, tuple[str, str]], subjects: dict[str, str]
    ) -> None:
        """Bind against caller's already permission-closed source manifest.

        Values and meanings must additionally come from typed source projectors;
        a matching source hash alone is not proof of a model-proposed value.
        """
        for fact in self.facts:
            if (
                evidence.get(fact.evidence_id)
                != (fact.subject_id, fact.evidence_sha256)
                or subjects.get(fact.subject_id) != fact.subject_title
            ):
                raise ValueError("Numeric catalog source/subject authority mismatch.")
        if any(subjects.get(row.subject_id) != row.title for row in self.subject_names):
            raise ValueError("Subject name differs from its verified identity.")


class NumericTemplate(Closed):
    """Provider text may reorder whole facts, never submit replacement values."""

    # Empty bounded provider fields are isolated at the known unit boundary.
    # Persisted BoundWording still requires nonempty, validated text.
    en: str = Field(min_length=0, max_length=1600, repr=False)
    zh_cn: str = Field(min_length=0, max_length=1600, repr=False)
    zh_tw: str = Field(min_length=0, max_length=1600, repr=False)

    def read(self, language: NumericLanguage) -> str:
        return (self.en, self.zh_cn, self.zh_tw)[_index(language)]

    def references(self, language: NumericLanguage) -> tuple[str, ...]:
        value = self.read(language)
        outside = _MARKER.sub("", value)
        if (
            not value
            or value != value.strip()
            or "[[" in outside
            or "]]" in outside
            or _UNBOUND_CHARACTER.search(outside) is not None
        ):
            raise ValueError("Numeric presentation contains unbound values or syntax.")
        return tuple(match[1] or match[2] for match in _MARKER.finditer(value))

    def render(
        self,
        catalog: NumericCatalog,
        language: NumericLanguage,
        *,
        detailed: bool = True,
    ) -> str:
        facts: dict[str, NumericFact | SubjectName] = {
            row.reference: row for row in catalog.facts
        }
        facts.update({row.reference: row for row in catalog.subject_names})
        expected = Counter(self.references("en"))
        for locale in LANGUAGES:
            refs = self.references(locale)
            if Counter(refs) != expected or not set(refs) <= facts.keys():
                raise ValueError("Numeric presentation changed fact references.")
        template = self.read(language)

        def expand_clause(clause: re.Match[str]) -> str:
            # Earlier prose cannot label a separate trailing group of numbers.
            # Keep natural inline wording compact, but retain the typed subject
            # and metric for standalone references in each sentence/clause.
            text = clause[0]
            has_prose = any(char.isalpha() for char in _MARKER.sub("", text))

            def expand(match: re.Match[str]) -> str:
                fact = facts[match[1] or match[2]]
                if isinstance(fact, NumericFact):
                    return fact.read(language, detailed=detailed, inline=has_prose)
                return fact.read(language, detailed=detailed)

            return _MARKER.sub(expand, text)

        rendered = re.sub(r"[^.!?。！？；;\n]+", expand_clause, template)
        if len(rendered) > 6000:
            raise ValueError("Rendered numeric wording exceeds the reader boundary.")
        return rendered


class NumericWordingProof(Closed):
    """Persisted proof is rebound to the exact server catalog, never trusted alone."""

    version: Literal["semantic-numeric-wording-v1"] = "semantic-numeric-wording-v1"
    catalog_sha256: Digest
    template: NumericTemplate
    rendered_sha256: Digest

    @classmethod
    def bind(cls, template: NumericTemplate, catalog: NumericCatalog) -> Self:
        rendered = {
            language: template.render(catalog, language) for language in LANGUAGES
        }
        return cls(
            catalog_sha256=catalog.sha256,
            template=template,
            rendered_sha256=_digest(rendered),
        )

    def validate_rendered(
        self, catalog: NumericCatalog, rendered: dict[NumericLanguage, str]
    ) -> None:
        if self.catalog_sha256 != catalog.sha256:
            raise ValueError("Numeric wording belongs to another catalog.")
        expected = {
            language: self.template.render(catalog, language) for language in LANGUAGES
        }
        if rendered != expected or self.rendered_sha256 != _digest(expected):
            raise ValueError("Numeric wording changed a bound semantic fact.")
