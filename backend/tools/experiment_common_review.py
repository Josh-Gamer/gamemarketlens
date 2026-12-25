"""Independent, in-memory review of an already authenticated shared draft.

The wire supplement carries identifiers and commitments, never excerpts. An
untrusted proposal cannot establish a semantic edge or its absence. Legacy
answers have no proposal. Keep their original request, text and IDs intact.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Literal

from pydantic import Field, StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import claim_graph as cg
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import common_key
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.strategy_contract import Hash, Key, fingerprint

if TYPE_CHECKING:
    from tools.experiment_custodian import LocalScope


class Premise(cg.Frozen):
    unit_id: Key
    statement: Hash


class Proposal(cg.Frozen):
    unit_id: Key
    statement: Hash
    classification: Literal[
        "observation",
        "quotation",
        "analysis_inference",
        "analysis_judgement",
        "scenario_assumption",
        "recommendation",
    ]
    subjects: tuple[Key, ...] = Field(min_length=1, max_length=6)
    evidence: tuple[Key, ...] = Field(min_length=1, max_length=12)
    contrary: tuple[Key, ...] = Field(max_length=12)
    premises: tuple[Premise, ...] = Field(max_length=16)
    direct: tuple[Key, ...] = Field(max_length=16)
    relation: cg.Relation | None
    uncertain: StrictBool


class Outline(cg.Frozen):
    version: Literal["shared-claim-outline-v1"]
    draft: Hash
    rights: Hash
    claims: tuple[Proposal, ...] = Field(min_length=1, max_length=144)

    @classmethod
    def capture(
        cls,
        prepared: Prepared,
        proposed: tuple[cg.Link, ...] | None = None,
        *,
        evidence: tuple[EvidenceUse, ...],
        uncertain: frozenset[str] = frozenset(),
    ) -> Outline:
        """Versioned output for new producers or an undecided legacy inventory."""
        units = prepared.packet["units"]
        words = {u["unit_id"]: digest(u) for u in units}
        choices = {link.unit_id: link for link in proposed or ()}
        if proposed is not None:
            prepared.compile(proposed)
        if not uncertain <= choices.keys():
            raise ValueError("Unbound uncertainty.")
        rows = []
        for u in units:
            key = u["unit_id"]
            suggestion = choices.get(key)
            parents = suggestion.depends_on if suggestion else ()
            rows.append(
                Proposal(
                    unit_id=key,
                    statement=words[key],
                    classification=u["classification"],
                    subjects=tuple(u.get("subject_ids", ["subject-0"])),
                    evidence=tuple(u["support"]),
                    contrary=tuple(u["contrary"]),
                    premises=tuple(
                        Premise(unit_id=p, statement=words[p]) for p in parents
                    ),
                    direct=parents,
                    relation=suggestion.relation if suggestion else None,
                    uncertain=suggestion is None or key in uncertain,
                )
            )
        return cls(
            version="shared-claim-outline-v1",
            draft=prepared.packet["edition_sha256"],
            rights=evidence_key_rows(evidence),
            claims=tuple(rows),
        )

    def check(self, prepared: Prepared, evidence: tuple[EvidenceUse, ...]) -> None:
        proposed = tuple(
            cg.Link(unit_id=x.unit_id, relation=x.relation, depends_on=x.direct)
            for x in self.claims
            if x.relation is not None
        )
        if self != self.capture(
            prepared,
            proposed or None,
            evidence=evidence,
            uncertain=frozenset(
                x.unit_id for x in self.claims if x.relation and x.uncertain
            ),
        ):
            raise ValueError("Different claim, premise, evidence or uncertainty.")


@dataclass(frozen=True, repr=False)
class Authority:
    """Re-read metadata separately, including the active lease and approval."""

    ticket: Hash
    lease: Hash
    head: Hash
    draft: Hash
    rights: Hash
    until: datetime


@dataclass(frozen=True, repr=False)
class Decision:
    question: Hash
    link: cg.Link
    supported: bool
    complete: bool


@dataclass(frozen=True, repr=False)
class Verified:
    authority: Authority
    common: Hash
    links: tuple[cg.Link, ...]
    automatic: int
    assisted: int
    personal: int
    audit: Hash

    @property
    def key(self) -> Hash:
        a = self.authority
        return digest(
            [
                "review-handoff-v1",
                a.ticket,
                a.lease,
                a.head,
                a.draft,
                a.rights,
                a.until.isoformat(),
                self.common,
                [link.model_dump(mode="json") for link in self.links],
                self.automatic,
                self.assisted,
                self.personal,
                self.audit,
            ]
        )


@dataclass(frozen=True, repr=False)
class Advice:
    """Optional main-thread suggestion, with no approval authority."""

    question: Hash
    disposition: cg.Link
    rationale: Hash
    alternatives: Hash
    uncertainty: Hash
    clearance: Hash


@dataclass(frozen=True, repr=False)
class Question:
    key: Hash
    unit: Row
    candidates: tuple[Row, ...]
    evidence: tuple[Row, ...]
    check: Callable[[], None]
    until: datetime
    advice: Advice | None
    display: LocalScope | None = None
    # Derived locally for the custodian. Never part of either arm's input.
    progress: tuple[int, int] | None = None


def _literal(unit: Row, records: Row) -> cg.Link | None:
    """Only a single literal, direct observation or attributed excerpt."""
    if len(unit["support"]) != 1 or unit["contrary"] or unit.get("subject_ids"):
        return None
    row = records[unit["support"][0]]
    if unit["draft"] != row["statement"]:
        return None
    if unit["classification"] == "observation" and row.get("kind") == "metadata":
        return cg.Link(unit_id=unit["unit_id"], relation="observation", depends_on=())
    if unit["classification"] == "quotation" and row.get("kind") == "player_text":
        return cg.Link(unit_id=unit["unit_id"], relation="testimony", depends_on=())
    return None


def review_rows(
    unit: Row, units: list[Row], records: Row
) -> tuple[tuple[Row, ...], tuple[Row, ...]]:
    """Keep preflight, human choices and evidence polarity in the same order."""
    subjects = set(unit.get("subject_ids", ["subject-0"]))
    candidates = tuple(
        row
        for row in units
        if row["unit_id"] != unit["unit_id"]
        and set(row.get("subject_ids", ["subject-0"])) <= subjects
    )
    references = tuple(records[k] for k in unit["support"] + unit["contrary"])
    return candidates, references


def verify(
    data: Prepared,
    outline: Outline,
    evidence: tuple[EvidenceUse, ...],
    *,
    authority: Authority,
    current: Callable[[], Authority],
    clock: Callable[[], datetime],
    deadline: datetime,
    custodian: Callable[[Question], Decision | None],
    assistance: Callable[[Hash], Advice | None] | None = None,
    clearance: Callable[[Hash], Hash | None] | None = None,
) -> Verified:
    """Reject uncertain decisions. No transport or access to either arm."""

    def check() -> None:
        if current() != authority or not clock() < authority.until <= deadline:
            raise PermissionError("Expired or changed review authority.")

    require_utc(deadline)
    require_utc(authority.until)
    check()
    packet = data.packet
    parts = {k: v for k, v in packet.items() if k != "edition_sha256"}
    records = packet["evidence"]
    if (
        not all(
            len(v) == 64 and set(v) <= set("abcdef0123456789") and v != "0" * 64
            for v in (authority.ticket, authority.lease, authority.head)
        )
        or fingerprint(parts) != authority.draft
        or outline.draft != authority.draft
        or len(evidence) != len(records)
        or {x.key: x.record for x in evidence}
        != {k: digest(v) for k, v in records.items()}
        or evidence_key_rows(evidence) != authority.rights
    ):
        raise PermissionError("Different independent evidence inventory.")
    for use in evidence:
        use.check(deadline)
        if use.license_sha256 == "0" * 64:
            raise PermissionError("No source license.")
    outline.check(data, evidence)
    cg._facts(data.original, records)
    if len({x.unit_id for x in outline.claims}) != len(outline.claims):
        raise ValueError("Duplicate claim identity.")
    links = []
    methods = []
    advice: list[Hash] = []
    units = packet["units"]
    direct_links = []
    for unit in units:
        check()
        direct_links.append(_literal(unit, records))
    count = direct_links.count(None)
    index = 0
    for unit, direct in zip(units, direct_links, strict=True):
        check()
        if direct is not None:
            links.append(direct)
            methods.append("literal")
            continue
        uid = unit["unit_id"]
        candidates, refs = review_rows(unit, units, records)
        key = digest(
            [
                authority.ticket,
                authority.lease,
                authority.head,
                outline.draft,
                authority.rights,
                uid,
            ]
        )
        check()
        # No content leaves this verifier. Only a scoped hash is passed to
        # an optional reader of independently cleared advisory records.
        cleared = clearance(key) if clearance is not None else None
        hint = None
        if (
            assistance is not None
            and clearance is not None
            and cleared
            and len(cleared) == 64
            and set(cleared) <= set("abcdef0123456789")
            and cleared != "0" * 64
        ):
            check()
            hint = assistance(key)
            check()
            if clearance(key) != cleared:
                raise PermissionError("Advisory clearance changed.")
            if hint is not None:
                if (
                    hint.question != key
                    or hint.disposition.unit_id != uid
                    or hint.clearance != cleared
                    or not all(
                        len(h) == 64
                        and set(h) <= set("abcdef0123456789")
                        and h != "0" * 64
                        for h in (
                            cleared,
                            hint.rationale,
                            hint.alternatives,
                            hint.uncertainty,
                        )
                    )
                ):
                    raise PermissionError("Mismatched advisory record.")
                advice.append(
                    digest(
                        [
                            key,
                            cleared,
                            hint.disposition.model_dump(mode="json"),
                            hint.rationale,
                            hint.alternatives,
                            hint.uncertainty,
                        ]
                    )
                )
        check()
        index += 1
        answer = custodian(
            Question(
                key,
                unit,
                candidates,
                refs,
                check,
                authority.until,
                hint,
                progress=(index, count),
            )
        )
        check()
        if (
            answer is None
            or answer.question != key
            or answer.link.unit_id != uid
            or answer.supported is not True
            or answer.complete is not True
        ):
            raise PermissionError("No confirmed semantic support and dependencies.")
        links.append(answer.link)
        methods.append("custodian")
    result = tuple(links)
    graph = data.compile(result)
    check()
    if graph.packet_sha256 != authority.draft:
        raise PermissionError("Changed common draft.")
    return Verified(
        authority,
        common_key(data, result),
        result,
        methods.count("literal"),
        len(advice),
        methods.count("custodian"),
        digest(
            [
                "shared-independent-v1",
                authority.ticket,
                authority.lease,
                authority.until.isoformat(),
                authority.head,
                authority.rights,
                outline.model_dump(mode="json"),
                graph.sha256,
                methods,
                advice,
            ]
        ),
    )


def evidence_key_rows(rows: tuple[EvidenceUse, ...]) -> Hash:
    return digest(
        [
            [
                x.key,
                x.record,
                x.license_sha256,
                sorted(x.control),
                sorted(x.candidate),
                x.valid_until.isoformat(),
                x.revoked,
            ]
            for x in rows
        ]
    )
