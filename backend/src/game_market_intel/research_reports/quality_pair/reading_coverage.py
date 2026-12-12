"""One source checklist for all languages. No private wording in the audit."""

from typing import Literal

from ..model_recovery import canonical_sha256
from . import passage_vote
from .content import Closed, Row

type Status = Literal["kept", "narrowed", "missing", "changed", "unsupported"]


class Coverage(Closed):
    meaning: Status
    scope: Status
    figures: Status


CHECKS = (
    " Compare the actual reading with source_reading against the original evidence. "
    "The source reading is a checklist, not an authority. In c grade meaning "
    "(each distinct experience, relationship, direction and rationale), scope "
    "(speaker, wording strength, conditions, limitations, time and version) and "
    "figures (each metric's own source, value, unit, store, market and date). "
    "Keep each supported element together in this paragraph. Scattered ingredients "
    "do not preserve a conclusion. Do not count another language or a footnote. "
    "Check the exact alternative being accepted. Use kept if intact or inapplicable, "
    "narrowed only when removing an unsupported inference without losing supported "
    "information, missing for omitted supported details, changed for altered or "
    "added claims, unsupported if no grounded reading is possible. For any issue "
    "or narrowing specify the affected words and reason in x. Distinct historical "
    "offers must identify their stores and dates without implying overlap."
)


def checklist(units: Row, evidence: Row) -> Row:
    """Bind the pre-edit claims, their scope and the ordered roles of the sources."""
    result = {}
    for key, row in units.items():
        refs = row["support"] + row["contrary"]
        if (
            row["unit_id"] != key
            or not refs
            or len(set(refs)) != len(refs)
            or any(evidence[r].get("model_allowed", True) is not True for r in refs)
        ):
            raise ValueError("An original reading needs distinct source roles.")
        result[key] = {
            "section": row["section"],
            "claim_sha256": passage_vote.duplicate_reading_digest(row),
            "support": list(row["support"]),
            "contrary": list(row["contrary"]),
            "sources": {ref: canonical_sha256(evidence[ref]) for ref in refs},
        }
    return result


def assess(vote: Row, grades: Row) -> None:
    """A positive verdict alone cannot override a reported loss of meaning."""
    vote["coverage"] = grades
    states = set(grades.values())
    if "unsupported" in states:
        if vote["action"] == "accept":
            vote.update(action="omit", reason="unsupported")
    elif states & {"missing", "changed"} and (
        vote["action"] == "accept"
        or vote["reason"]
        in {"missing_qualification", "overstatement", "conflicting_fields"}
    ):
        vote.update(
            action="revise",
            reason="overstatement" if "changed" in states else "missing_qualification",
        )


def reconcile(plan: Row, published: Row, final: Row) -> Row:
    """Check actual winners after placement, deduplication and any local repair."""
    locations = final["locations"]
    kept = {k for k, v in locations.items() if v["action"] == "retain"}
    if locations.keys() != plan.keys() or published.keys() != kept:
        raise ValueError("Language edition does not account for every original.")
    results: Row = {}
    for key, expected in plan.items():
        place = locations[key]
        action = place["action"]
        if action == "exclude":
            if not place.get("reason", "").strip():
                raise ValueError("Unexplained reading exclusion.")
            results[key] = {"action": action, "reason": place["reason"]}
            continue
        target = key if action == "retain" else place["retained"]
        if action not in {"retain", "duplicate"} or target not in kept:
            raise ValueError("Missing direct reading destination.")
        reading = published[target]
        vote = final["decisions"][target]
        digest = passage_vote.duplicate_reading_digest(reading)
        refs = expected["support"] + expected["contrary"]
        grades = Coverage.model_validate(vote["coverage"]).model_dump()
        if (
            reading["unit_id"] != target
            or not reading["draft"]
            or not vote["explanation"].strip()
            or reading["section"] != place["section"]
            or expected["claim_sha256"] != plan[target]["claim_sha256"]
            or reading["support"] != expected["support"]
            or reading["contrary"] != expected["contrary"]
            or sorted(vote["evidence_ids"]) != sorted(refs)
            or vote["action"] != "accept"
            or vote["reason"] != "supported"
            or not set(grades.values()) <= {"kept", "narrowed"}
            or digest != final["reviewed_sha256"].get(target)
            or (action == "duplicate" and digest != place.get("reading_sha256"))
        ):
            raise ValueError("Final location lost its reviewed meaning or references.")
        results[key] = {
            "action": action,
            "paragraph": target,
            "section": reading["section"],
            "coverage": grades,
            "reading_sha256": digest,
        }
    return results
