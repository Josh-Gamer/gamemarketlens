"""Content review runs only on the immutable facts and prepared strategic proposals."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import (
    JointClaim,
    JointFact,
    JointSourceRecord,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_study_packets import (
    ContentReview,
    ContentVote,
    Review,
)
from game_market_intel.research_reports.report_language import (
    NUMERIC_ANCHOR_PATTERN,
    SOURCE_LINK_PATTERN,
)
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_contract import fingerprint as sha
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_numeric_facts import NumericTemplate
from game_market_intel.research_reports.strategy_semantic_artifact import (
    review_draft,
    semantic_input,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftSynthesis,
    PreparedSynthesis,
    prepare_synthesis,
)

from .core import encoded

type Row = dict[str, Any]


class Closed(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class WordEdit(Closed):
    field: Literal[
        "text",
        "rationale",
        "limitations",
        "condition",
        "validation_metric",
        "stop_condition",
    ]
    wording: NumericTemplate


class ContentEdit(Closed):
    unit_id: str
    # Withdrawal uses null for both fields. A strategic item can change only existing
    # wording.
    replacement: str | None = Field(max_length=12000)
    fields: list[WordEdit] | None = Field(max_length=6)


class ContentChanges(Closed):
    edition_sha256: str
    changes: list[ContentEdit] = Field(max_length=144)


def edition(**parts: Any) -> Row:
    return {**parts, "edition_sha256": sha(parts)}


def word_fields(proposal: Row) -> Row:
    return {
        k: v
        for k in (
            "text",
            "rationale",
            "limitations",
            "condition",
            "validation_metric",
            "stop_condition",
            "priority",
        )
        if (v := proposal.get(k)) is not None
    }


def source_record(fact: JointFact, source: JointSourceRecord) -> Row:
    return {
        **fact.model_dump(
            mode="json",
            include={
                "stream",
                "kind",
                "statement",
                "source_id",
                "locator",
                "section_id",
                "language",
                "polarity",
            },
        ),
        "url": source.canonical_url,
        "attribution": source.attribution,
        "retrieved_at": source.model_dump(mode="json")["retrieved_at"],
    }


def claim_unit(claim: JointClaim) -> Row:
    return {
        "unit_id": claim.claim_id,
        "draft": claim.statement,
        "classification": claim.classification,
        "section": claim.section_id,
        "support": list(claim.fact_ids),
        "contrary": [],
    }


def input_packet(
    original: JointReportExport,
    bundle: CompetitionBundle | StrategyBundle | NewsStrategyBundle,
    synthesis: PreparedSynthesis,
    now: datetime,
    lineage: list[list[Any]],
    *,
    finding_ids: frozenset[str] | None = None,
) -> tuple[Row, list[str]]:
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    units: list[Row] = []
    evidence: Row = {}
    excluded: list[str] = []
    for c in original.report.report_claims:
        if not c.fact_ids or any(not facts[i].model_eligible for i in c.fact_ids):
            excluded.append(c.claim_id)
            continue
        for i in c.fact_ids:
            fact = facts[i]
            source = sources[fact.source_id]
            evidence[i] = source_record(fact, source)
        units.append(claim_unit(c))
    visible: Row = semantic_input(bundle, now=now)
    refs = {e["evidence_id"]: e for e in visible["evidence"]}
    draft: Row = review_draft(synthesis)
    excluded.extend(draft["excluded"])
    for proposal in draft["findings"]:
        key = proposal["finding_id"]
        if finding_ids is not None and key not in finding_ids:
            excluded.append(key)
            continue
        cited = proposal["supports"] + proposal["counterevidence"]
        if not cited or any(not refs[r]["model_allowed"] for r in cited):
            excluded.append(key)
            continue
        for r in cited:
            evidence[r] = refs[r]
        fields = {
            f: (w["en"] if isinstance(w, dict) else w)
            for f, w in word_fields(proposal).items()
        }
        units.append(
            dict(
                unit_id=key,
                draft=fields,
                classification=proposal["kind"],
                section=proposal["section"],
                subject_ids=proposal["subject_ids"],
                confidence=proposal["confidence"],
                support=proposal["supports"],
                contrary=proposal["counterevidence"],
            )
        )
    if len({u["unit_id"] for u in units}) != len(units):
        raise ValueError("Duplicate content identity.")
    return edition(
        subject=original.report.research_object.title,
        units=units,
        evidence=evidence,
        input_set_sha256=sha(lineage),
    ), excluded


def read_votes(result: ContentReview | Review, packet: Row) -> dict[str, Row]:
    if result.edition_sha256 != packet["edition_sha256"]:
        raise ValueError("Review points to another edition.")
    items = {u["unit_id"]: u for u in packet["units"]}
    rows = (
        tuple(result.decisions)
        if isinstance(result, ContentReview)
        else tuple(result.verdicts)
    )
    if len(rows) != len(items) or {r.unit_id for r in rows} != items.keys():
        raise ValueError("Missing, extra or duplicate review decision.")
    by_id = {}
    for r in rows:
        src = items[r.unit_id]
        if isinstance(r, ContentVote):
            supplied = set(src["support"] + src["contrary"])
            if (
                not r.evidence_ids
                or len(set(r.evidence_ids)) != len(r.evidence_ids)
                or not set(r.evidence_ids) <= supplied
            ):
                raise ValueError("Review points outside the permitted evidence.")
        elif r.action == "accept" and src["reading"] is None:
            raise ValueError("No reading text to accept.")
        by_id[r.unit_id] = r.model_dump(mode="json")
    return by_id


def subset_evidence(packet: Row, units: list[Row]) -> Row:
    needed = {r for u in units for r in u["support"] + u["contrary"]}
    return {k: v for k, v in packet["evidence"].items() if k in needed}


def partition(packet: Row, votes: dict[str, Row]) -> tuple[dict[str, Row], Row | None]:
    accepted = {}
    repair = []
    for unit in packet["units"]:
        key = unit["unit_id"]
        vote = votes[key]
        if vote["action"] == "accept" and set(
            unit["support"] + unit["contrary"]
        ) <= set(vote["evidence_ids"]):
            accepted[key] = unit
        elif vote["action"] == "revise":
            repair.append(unit)
    if not repair:
        return accepted, None
    request = edition(
        subject=packet["subject"],
        parent=packet["edition_sha256"],
        units=repair,
        first_review=sha(votes),
        decisions={u["unit_id"]: votes[u["unit_id"]] for u in repair},
        evidence=subset_evidence(packet, repair),
    )
    return accepted, request


def revised_units(
    packet: Row,
    patch: ContentChanges,
    raw_draft: Row,
    bundle: CompetitionBundle,
    now: datetime,
) -> tuple[Row | None, dict[str, Row]]:
    if patch.edition_sha256 != packet["edition_sha256"]:
        raise ValueError("Revision references another edition.")
    items = {u["unit_id"]: u for u in packet["units"]}
    if (
        len(patch.changes) != len(items)
        or {p.unit_id for p in patch.changes} != items.keys()
    ):
        raise ValueError("Revision coverage differs.")
    revised = {}
    wordings = {}
    proposals = {p["finding_id"]: p for p in raw_draft["findings"]}
    for row in patch.changes:
        key = row.unit_id
        unit = items[key]
        if row.fields is None and row.replacement is None:
            continue
        if isinstance(unit["draft"], str):
            if (
                row.fields is not None
                or not row.replacement
                or not row.replacement.strip()
            ):
                continue
            if unit["classification"] == "quotation":
                continue
            text = row.replacement.strip()
            cited = (packet["evidence"][i] for i in unit["support"] + unit["contrary"])
            facts = "\n".join(f"{item['statement']}\n{item['url']}" for item in cited)
            if text != unit["draft"] and all(
                set(re.findall(pattern, text)) <= set(re.findall(pattern, facts))
                for pattern in (NUMERIC_ANCHOR_PATTERN, SOURCE_LINK_PATTERN)
            ):
                revised[key] = {**unit, "draft": text}
            continue
        if (
            row.replacement is not None
            or not row.fields
            or len({e.field for e in row.fields}) != len(row.fields)
        ):
            continue
        proposal = deepcopy(proposals[key])
        if any(proposal[e.field] is None for e in row.fields):
            continue
        for edit in row.fields:
            proposal[edit.field] = edit.wording.model_dump(mode="json")
        # Keep the other proposals/dependencies intact, then isolate the targeted typed
        # result.
        data = {
            **raw_draft,
            "findings": [
                proposal if p["finding_id"] == key else p for p in raw_draft["findings"]
            ],
        }
        prepared = prepare_synthesis(
            DraftSynthesis.model_validate_json(encoded(data)), bundle, now=now
        )
        checked: Row = review_draft(prepared)
        candidate = next(
            (p for p in checked["findings"] if p["finding_id"] == key),
            None,
        )
        if candidate is None:
            continue
        fields = word_fields(candidate)
        display = {
            k: (v["en"] if isinstance(v, dict) else v) for k, v in fields.items()
        }
        if display != unit["draft"]:
            revised[key] = {**unit, "draft": display}
            wordings[key] = fields
    if not revised:
        return None, {}
    rows = [revised[k] for k in items if k in revised]
    return edition(
        subject=packet["subject"],
        parent=packet["edition_sha256"],
        patch=sha(patch.model_dump(mode="json")),
        units=rows,
        evidence=subset_evidence(packet, rows),
    ), wordings
