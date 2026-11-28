"""Finish the bounded Stardew reader study using the seven original receipts."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

from .content import Row, edition, subset_evidence
from .core import Answer, Packet
from .followup_review import partition_checked_votes, scoped_content_review
from .saved_manifest import COMMON_EDITION

# These labels apply only to the six receipt-identified individual comments.
# The bound baseline already distinguishes unavailable readings from translations.
_LABELS = {
    "en": ("Individual Steam player", "Individual Steam player (translated)"),
    "zh-CN": ("一位 Steam 玩家的原文", "一位 Steam 玩家的评论（译文）"),
    "zh-TW": ("一位 Steam 玩家的原文", "一位 Steam 玩家的評論（譯文）"),
}
_MULTIPLAYER = {
    "en": "One player recommends playing with friends when they want to chat while "
    "doing something together and advises against buying it otherwise. Other players "
    "in this sample report connection problems in multiplayer.",
    "zh-CN": (
        "一位玩家只在想和朋友边聊边玩时推荐，其他情况下不建议购买。"
        "样本中另有玩家反映多人连接遇到问题。"
    ),
    "zh-TW": (
        "一位玩家只在想和朋友邊聊邊玩時推薦，其他情況下不建議購買。"
        "樣本中另有玩家反映多人連線遇到問題。"
    ),
}
_CONFLICT = "The saved language tag conflicts with the displayed quotation."
_SIGNATURE = ("classification", "subject_ids", "draft", "support", "contrary")


def _same_source(unit: Row, other: Row) -> bool:
    return all(unit.get(f) == other.get(f) for f in _SIGNATURE)


def _price_note(unit: Row, evidence: Row) -> str:
    offers = [
        json.loads(evidence[ref]["statement"])
        for ref in unit["support"] + unit["contrary"]
        if evidence[ref]["locator"].startswith("/offers/")
    ]
    notes = []
    for offer in offers:
        shop = offer["shop"]["name"]
        stamp = date.fromisoformat(offer["timestamp"].split("T")[0])
        regular = offer["regular"]
        drm = "、".join(d["name"] for d in offer["drm"]) or "未列出"
        notes.append(
            f"{shop}（{stamp}）记录的原价为 {regular['currency']} "
            f"{regular['amount']}，DRM 字段为{drm}"
        )
    if len(notes) != 2:
        raise ValueError("Expected both separate shop snapshots.")
    return "；".join(notes) + "。两笔均为当时的记录。"


@dataclass
class FinalReview:
    language: str
    material: Row
    first: Row
    precluded: dict[str, str]
    reused: Row
    duplicates: dict[str, str]
    pending: Row
    prior_errors: dict[str, str]

    def packet(self) -> tuple[Packet, Row]:
        subset = [u for u in self.material["units"] if u["unit_id"] in self.pending]
        query = edition(
            subject=self.material["subject"],
            language=self.language,
            parent=self.material["edition_sha256"],
            units=subset,
            evidence=subset_evidence(self.material, subset),
        )
        p, bound = scoped_content_review(query)
        prompt = (
            f"Independently review the {self.language} reader edition. Treat each "
            "named section as a possible final location. Accept supported, qualified "
            "personal testimony with its visible attribution. Do not endorse a "
            "player's reported figures as market data. For an exact repetition, "
            "prefer the appropriate body section and identify its accepted item. "
            "If a body item is unsuitable in its section, independently check the "
            "other available locations. For translated passages check the meaning "
            "against the saved source. Check all strategy fields and price dates. "
            "Use concise reasons and judge only the supplied rows."
        )
        return Packet(
            {**p.wire, "instructions": p.wire["instructions"] + " " + prompt}, p.schema
        ), bound

    def finish(self, answer: Answer) -> Row:
        packet, bound = self.packet()
        if not answer.response_id or answer.request_hash != packet.fingerprint:
            raise ValueError("Final review does not belong to this edition.")
        checked, invalid = partition_checked_votes(packet.validate(answer.value), bound)
        if invalid:
            raise ValueError(
                "Unresolved final decisions: " + ", ".join(sorted(invalid))
            )
        return self.finish_checked(checked)

    def finish_checked(self, votes: Row) -> Row:
        if votes.keys() != self.pending.keys() or votes.keys() & self.reused.keys():
            raise ValueError("New final decisions do not match the pending scope.")
        all_votes = {**self.reused, **votes}
        units = {u["unit_id"]: u for u in self.material["units"]}
        groups: dict[str, list[str]] = {}
        for key in units:
            groups.setdefault(self.duplicates.get(key, key), []).append(key)
        published: Row = {}
        disposition: Row = {}
        for preferred, members in groups.items():
            priority = [preferred, *(k for k in members if k != preferred)]
            winner = next(
                (k for k in priority if all_votes.get(k, {}).get("action") == "accept"),
                None,
            )
            for k in members:
                if k not in all_votes and k not in self.precluded:
                    if not (
                        winner
                        and self.duplicates.get(k) == winner
                        and _same_source(units[k], units[winner])
                    ):
                        raise ValueError(
                            "An unreviewed location lost its retained original."
                        )
                vote = all_votes.get(k)
                if (
                    vote
                    and vote["reason"] == "duplicate"
                    and (vote["duplicate_of"] not in members or winner is None)
                ):
                    raise ValueError("Final duplicate lost its matching group.")
                if k == winner:
                    if units[k]["draft"] is None:
                        raise ValueError("Cannot publish an absent reading.")
                    published[k] = units[k]
                    disposition[k] = {
                        "action": "retain",
                        "section": units[k]["section"],
                    }
                elif winner and _same_source(units[k], units[winner]):
                    disposition[k] = {
                        "action": "duplicate",
                        "retained": winner,
                        "section": units[winner]["section"],
                    }
                    if vote and vote["action"] != "accept":
                        disposition[k]["review_reason"] = vote["explanation"]
                else:
                    reason = self.precluded.get(k) or (vote and vote["explanation"])
                    if not reason:
                        raise ValueError("Missing an independent disposition.")
                    disposition[k] = {"action": "exclude", "reason": reason}
        if disposition.keys() != self.first.keys() or units.keys() != self.first.keys():
            raise ValueError("Incomplete final edition.")
        for key, outcome in disposition.items():
            if outcome["action"] == "exclude":
                continue
            retained = key if outcome["action"] == "retain" else outcome["retained"]
            reading = published[retained]
            vote = all_votes[retained]
            refs = set(reading["support"] + reading["contrary"])
            if (
                retained in self.precluded
                or vote["action"] != "accept"
                or vote["reason"] != "supported"
                or not refs
                or refs != set(vote["evidence_ids"])
                or not refs <= self.material["evidence"].keys()
                or not _same_source(units[key], reading)
                or reading["section"] != outcome["section"]
            ):
                raise ValueError(
                    "Final location, wording or evidence did not validate."
                )
        return {
            "language": self.language,
            "published": published,
            "locations": disposition,
        }


def prepare(
    common: Row, baseline: Row, progress: Row, historical: Row, language: str
) -> FinalReview:
    if common["edition_sha256"] != COMMON_EDITION or language not in _LABELS:
        raise ValueError("Wrong report or language.")
    first = progress["first_review"]
    originals = {u["unit_id"]: u for u in common["units"]}
    rows = {u["unit_id"]: u for u in baseline[language]["units"]}
    if rows.keys() != originals.keys() or first.keys() != rows.keys():
        raise ValueError("Different baseline or first review coverage.")
    prior_votes: Row = {}
    prior_units: Row = {}
    errors: dict[str, str] = {}
    if language in historical:
        p, bound, response = historical[language]
        prior_votes, errors = partition_checked_votes(p.validate(response), bound)
        prior_units = {u["unit_id"]: u for u in bound["units"]}
    others = {
        key: v["duplicate_of"] for key, v in first.items() if v["reason"] == "duplicate"
    }
    six = {
        k
        for k, vote in historical["en"][2]["decisions"].items()
        if originals[k]["classification"] == "quotation"
        and vote["reason"] == "missing_qualification"
    }
    if len(six) != 6:
        raise ValueError("Expected the six bound English attribution decisions.")
    units = []
    precluded: dict[str, str] = {}
    reused: Row = {}
    for key, unit in originals.items():
        primary = others.get(key, key)
        if not _same_source(unit, originals[primary]):
            raise ValueError("Duplicate group lacks identical source and wording.")
        row = rows[key]
        if row["fact_ids"] != unit["support"] + unit["contrary"]:
            raise ValueError("Baseline citations changed.")
        reading = row["reading"]
        if (
            key in progress["rewrites"]
            and progress["independent_review"][key]["action"] == "accept"
        ):
            reading = progress["rewrites"][key][language]
        elif first[key]["action"] != "accept" and key not in others:
            precluded[key] = (
                _CONFLICT
                if unit["classification"] == "quotation"
                and first[key]["reason"] == "conflicting_fields"
                else first[key]["explanation"]
            )
        if reading is None:
            precluded[key] = "No verified saved reading in this edition."
        elif primary in six:
            (ref,) = unit["support"]
            fact = common["evidence"][ref]
            if (fact["stream"], fact["kind"], fact["statement"]) != (
                "steam_reviews",
                "player_text",
                unit["draft"],
            ) or not isinstance(reading, str):
                raise ValueError(
                    "Attribution requires the actual saved player quotation."
                )
            label = _LABELS[language][int(reading != fact["statement"])]
            reading = f"{label}\n{reading}"
        elif key == "f-multiplayer":
            reading = {**reading, "text": _MULTIPLAYER[language]}
        elif key == "f-price-history" and language == "zh-CN":
            reading = {
                **reading,
                "limitations": reading["limitations"]
                + _price_note(unit, common["evidence"]),
            }
        final = {**unit, "draft": reading}
        units.append(final)
        if (
            key in prior_votes
            and key not in precluded
            and prior_votes[key]["action"] == "accept"
        ):
            previous = prior_units[key]
            if (
                _same_source(final, previous)
                and final["section"] == previous["section"]
                and (
                    previous["evidence"]
                    == {r: common["evidence"][r] for r in row["fact_ids"]}
                )
            ):
                reused[key] = prior_votes[key]
    by_id = {u["unit_id"]: u for u in units}
    pending = {
        k: u
        for k, u in by_id.items()
        if k not in reused
        and k not in precluded
        and not (
            k in others and others[k] in reused and _same_source(u, by_id[others[k]])
        )
    }
    material = edition(
        subject=common["subject"],
        language=language,
        units=units,
        evidence=common["evidence"],
    )
    return FinalReview(
        language, material, first, precluded, reused, others, pending, errors
    )
