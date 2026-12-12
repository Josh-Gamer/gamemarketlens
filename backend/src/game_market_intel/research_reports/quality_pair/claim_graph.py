"""Compile the restricted candidate from the permission-closed content packet.

The canonical report and prepared strategy remain the evidence owners. The
graph binds their records, typed observations and individual placements without
copying source documents into review receipts or changing legacy trial ballots.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import ConfigDict, Field, model_validator

from game_market_intel.publication.reader import offer_owner

from ..joint_contract import JointSectionId
from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash, Key, StrategyEvidence, fingerprint
from . import content, reading_coverage
from .content import Closed, Row
from .core import encoded
from .editions import ROLE_WORDS


class Frozen(Closed):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=False)


class Fact(Frozen):
    evidence: Key
    source: Key
    record_sha256: Hash
    subject: Key
    fact_id: Key
    locator: str
    kind: str
    attribution: str
    observed: str
    time_basis: str
    scope: str
    # Exact structured offer, including the supplier's scale and time range,
    # remains with the report. Never infer a shared price window across stores.
    store: str | None = None
    region: str | None = None
    platforms: tuple[str, ...] = ()
    amount: str | None = None
    currency: str | None = None
    detail_sha256: Hash | None = None


type Relation = Literal[
    "observation",
    "testimony",
    "interpretation",
    "experience_contrast",
    "scenario",
    "action",
    "market_rank",
    "substitution",
    "audience_overlap",
    "commercial_rivalry",
]

# No source family in this candidate measures these market relationships.
UNMEASURED = frozenset(
    {"market_rank", "substitution", "audience_overlap", "commercial_rivalry"}
)


class Link(Frozen):
    unit_id: Key
    relation: Relation
    depends_on: tuple[Key, ...] = Field(max_length=16)


class FieldText(Frozen):
    field: Literal[
        "text",
        "rationale",
        "limitations",
        "condition",
        "validation_metric",
        "stop_condition",
        "priority",
    ]
    text: str = Field(min_length=1, max_length=12000)


class Claim(Frozen):
    link: Link
    classification: Literal[
        "observation",
        "quotation",
        "analysis_inference",
        "analysis_judgement",
        "scenario_assumption",
        "recommendation",
    ]
    subjects: tuple[Key, ...] = Field(min_length=1, max_length=6)
    confidence: Literal["limited", "moderate", "strong"] | None
    fields: tuple[FieldText, ...]
    supports: tuple[Key, ...] = Field(min_length=1, max_length=12)
    contradicts: tuple[Key, ...] = Field(max_length=12)
    section: JointSectionId
    version: Hash
    equivalent: Hash

    @property
    def key(self) -> str:
        return self.link.unit_id

    @property
    def refs(self) -> tuple[str, ...]:
        return self.supports + self.contradicts

    @model_validator(mode="after")
    def scope(self) -> Self:
        names = {w.field for w in self.fields}
        if (
            "text" not in names
            or len(names) != len(self.fields)
            or any(not w.text.strip() for w in self.fields)
            or len(self.refs) != len(set(self.refs))
            or len(self.subjects) != len(set(self.subjects))
            or len(self.link.depends_on) != len(set(self.link.depends_on))
        ):
            raise ValueError("Ambiguous claim, evidence role or dependency.")
        kind = self.classification
        role = self.link.relation
        fixed = {
            "observation": "observation",
            "quotation": "testimony",
            "scenario_assumption": "scenario",
            "recommendation": "action",
        }
        if fixed.get(kind, role) != role or (
            kind not in fixed and role in fixed.values()
        ):
            raise ValueError("Incompatible claim role.")
        if kind in ("analysis_judgement", "scenario_assumption", "recommendation"):
            if not self.confidence or not {"rationale", "limitations"} <= names:
                raise ValueError("Unqualified strategic finding.")
        if role == "action" and (not self.link.depends_on or names != set(ROLE_WORDS)):
            raise ValueError("Action lacks a premise or validation and stop criteria.")
        if role == "experience_contrast" and len(self.subjects) < 2:
            raise ValueError("Comparison lacks a separate reference subject.")
        return self


class Graph(Frozen):
    version: Literal["claim-evidence-v1"] = "claim-evidence-v1"
    original_sha256: Hash
    packet_sha256: Hash
    parent: Hash | None
    facts: tuple[Fact, ...] = Field(min_length=1, max_length=192)
    claims: tuple[Claim, ...] = Field(min_length=1, max_length=144)

    @property
    def sha256(self) -> str:
        return digest(self.model_dump(mode="json"))

    @property
    def index(self) -> dict[str, Claim]:
        return {item.key: item for item in self.claims}

    def affected(
        self,
        *,
        evidence: frozenset[str] = frozenset(),
        claims: frozenset[str] = frozenset(),
    ) -> frozenset[str]:
        """Include counterevidence, editorial copies and transitive dependants."""
        if not claims <= self.index.keys() or not evidence <= {
            f.evidence for f in self.facts
        }:
            raise ValueError("Unknown change origin.")
        changed = set(claims)
        changed.update(c.key for c in self.claims if evidence.intersection(c.refs))
        while True:
            copies = {c.equivalent for c in self.claims if c.key in changed}
            more = {
                c.key
                for c in self.claims
                if c.equivalent in copies or changed.intersection(c.link.depends_on)
            }
            if more <= changed:
                return frozenset(changed)
            changed.update(more)

    def destinations(self) -> dict[str, str]:
        # A synthesis is not a duplicate of a premise. For repeated observations
        # prefer a body placement and always point directly to an actual winner.
        winners: dict[str, str] = {}
        for c in sorted(self.claims, key=lambda c: c.section == "executive_summary"):
            winners.setdefault(c.equivalent, c.key)
        return {c.key: winners[c.equivalent] for c in self.claims}


def _facts(original: JointReportExport, evidence: Row) -> dict[str, Fact]:
    catalog = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    result = {}
    for key, row in sorted(evidence.items()):
        if key not in catalog:
            bound = StrategyEvidence.model_validate_json(encoded(row))
            if bound.evidence_id != key or not (
                bound.model_allowed and bound.web_allowed and bound.pdf_allowed
            ):
                raise ValueError("Unbound or ineligible supplemental evidence.")
            result[key] = Fact(
                evidence=key,
                source=bound.source_id,
                record_sha256=digest(row),
                subject=bound.subject_id,
                fact_id=bound.original_fact_id,
                locator=bound.locator,
                kind=bound.nature,
                attribution=bound.attribution,
                observed=bound.observed_at.isoformat(),
                time_basis=bound.time_basis,
                scope=bound.reading_extent,
            )
            continue
        f = catalog[key]
        src = sources[f.source_id]
        if not f.model_eligible or row != content.source_record(f, src):
            raise ValueError("Saved evidence changed or is not model eligible.")
        offer = offer_owner(original, f)
        if f.kind == "offer" and not offer:
            raise ValueError("Offer lacks its retained record.")
        result[key] = Fact(
            evidence=key,
            source=f.source_id,
            record_sha256=digest(row),
            subject="subject-0",
            fact_id=key,
            locator=f.locator,
            kind=f.kind,
            attribution=src.attribution,
            observed=offer.timestamp.isoformat() if offer else row["retrieved_at"],
            time_basis="source_observation" if offer else "retrieved_snapshot",
            scope="individual_account" if f.kind == "player_text" else f.kind,
            store=offer.shop.name if offer else None,
            region=original.pricing.binding.country
            if offer and original.pricing
            else None,
            platforms=tuple(p.name for p in offer.platforms) if offer else (),
            amount=str(offer.price.amount) if offer else None,
            currency=offer.price.currency if offer else None,
            detail_sha256=digest(offer.model_dump(mode="json")) if offer else None,
        )
    return result


def wording(draft: object) -> tuple[FieldText, ...]:
    fields = {"text": draft} if isinstance(draft, str) else draft
    if not isinstance(fields, dict) or fields.keys() - set(ROLE_WORDS):
        raise ValueError("Unknown wording fields.")
    return tuple(
        FieldText.model_validate({"field": name, "text": fields[name]})
        for name in ROLE_WORDS
        if name in fields
    )


def _compile(
    units: Row, facts: dict[str, Fact], links: tuple[Link, ...]
) -> tuple[Claim, ...]:
    by_key = {link.unit_id: link for link in links}
    if (
        not units
        or len(units) > 144
        or len(by_key) != len(links)
        or by_key.keys() != units.keys()
    ):
        raise ValueError("Every placement needs one typed link.")
    pending = dict(by_key)
    built: dict[str, Claim] = {}
    while pending:
        ready = [
            k for k, link in pending.items() if set(link.depends_on) <= built.keys()
        ]
        if not ready:
            raise ValueError("Circular or dangling claim dependency.")
        for key in ready:
            link = pending.pop(key)
            row = units[key]
            refs = tuple(row["support"] + row["contrary"])
            subjects = tuple(row.get("subject_ids", ["subject-0"]))
            if {facts[r].subject for r in refs} != set(subjects):
                raise ValueError("Evidence does not cover exactly the named subjects.")
            if any(
                not set(built[k].subjects) <= set(subjects) for k in link.depends_on
            ):
                raise ValueError("Dependency imports an unbound subject.")
            details = [facts[r].model_dump(mode="json") for r in refs]
            inputs = [built[k].version for k in link.depends_on]
            synthesis = row["section"] == "executive_summary" and row[
                "classification"
            ] not in ("observation", "quotation")
            meaning = digest(
                [
                    {k: v for k, v in row.items() if k not in ("unit_id", "section")},
                    details,
                    link.relation,
                    link.depends_on,
                    inputs,
                    synthesis,
                ]
            )
            built[key] = Claim(
                link=link,
                classification=row["classification"],
                subjects=subjects,
                confidence=row.get("confidence"),
                fields=wording(row["draft"]),
                supports=tuple(row["support"]),
                contradicts=tuple(row["contrary"]),
                section=row["section"],
                equivalent=meaning,
                version=digest([meaning, key, row["section"]]),
            )
    return tuple(built[k] for k in units)


def compile_graph(
    original: JointReportExport,
    original_sha256: str,
    packet: Row,
    links: tuple[Link, ...],
    *,
    previous: Graph | None = None,
) -> Graph:
    """Use the server's input_packet or its reviewed revision, never a model catalog."""
    parts = {k: v for k, v in packet.items() if k != "edition_sha256"}
    if (
        packet.get("edition_sha256") != fingerprint(parts)
        or packet["subject"] != original.report.research_object.title
    ):
        raise ValueError("Different input packet or subject.")
    units = {u["unit_id"]: u for u in packet["units"]}
    if len(units) != len(packet["units"]):
        raise ValueError("Repeated placement.")
    evidence = packet["evidence"]
    inventory = reading_coverage.checklist(units, evidence)
    if set(evidence) != {r for item in inventory.values() for r in item["sources"]}:
        raise ValueError("Inventory differs from the evidence set.")
    facts = _facts(original, evidence)
    saved = {c.claim_id: c for c in original.report.report_claims}
    if previous and packet.get("parent") != previous.sha256:
        raise ValueError("Revision lacks the exact shared parent.")
    for key, row in units.items():
        if key.startswith("claim-") and key not in saved:
            raise ValueError("Unknown saved claim.")
        if key in saved and (
            row["support"] != list(saved[key].fact_ids)
            or row["contrary"]
            or row["classification"] != saved[key].classification
            or row["section"] != saved[key].section_id
            or (
                (not previous or saved[key].classification == "quotation")
                and row["draft"] != saved[key].statement
            )
        ):
            raise ValueError("Saved claim lineage differs.")
    graph = Graph(
        original_sha256=original_sha256,
        packet_sha256=packet["edition_sha256"],
        parent=previous.sha256 if previous else None,
        facts=tuple(facts.values()),
        claims=_compile(units, facts, links),
    )
    if previous and (
        previous.original_sha256 != original_sha256
        or previous.facts != graph.facts
        or tuple(previous.index) != tuple(graph.index)
        or any(
            (a.supports, a.contradicts, a.subjects, a.classification, a.section)
            != (b.supports, b.contradicts, b.subjects, b.classification, b.section)
            for a, b in zip(previous.claims, graph.claims, strict=True)
        )
    ):
        raise ValueError("A revision cannot rewrite evidence or original lineage.")
    return graph
