"""Compose a successor from the original evidence and reviewed wording."""

from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import passage_vote
from .content import Row
from .edition_review import final_locations


def _reviewed_readings(units: Row, localized: Row, published: Row, final: Row) -> Row:
    """Recover accepted corrections folded into another body paragraph."""
    locations = final["locations"]
    passage_vote.check_duplicate_destinations(units, published, locations)
    readings = {**localized, **published}
    audit = final.get("repair", {})
    for key in audit.get("accepted", ()):
        if key in published:
            continue
        place = locations[key]
        vote = final["decisions"].get(key)
        if (
            place["action"] != "duplicate"
            or not vote
            or vote["action"] != "accept"
            or vote["reason"] != "supported"
            or vote["duplicate_of"] is not None
            or vote != audit["decisions"].get(key)
        ):
            raise ValueError("Missing reviewed copy or retained paragraph.")
        # Localized rows precede repair. Restore only the wording and speaker
        # bound to both the independent decision and the retained destination.
        target = published[place["retained"]]
        copy = {**localized[key], "draft": target["draft"]}
        credit = "reader_visible_source_credit"
        if credit in target:
            copy[credit] = target[credit]
        digest = passage_vote.duplicate_reading_digest(copy)
        refs = copy["support"] + copy["contrary"]
        if (
            digest != place.get("reading_sha256")
            or digest != final["reviewed_sha256"].get(key)
            or sorted(vote["evidence_ids"]) != sorted(refs)
        ):
            raise ValueError("Merged correction differs from its independent review.")
        readings[key] = copy
    return readings


def apply_decisions(
    language: ReportLanguage,
    units: Row,
    localized: Row,
    published: Row,
    final: Row,
    proposals: Row,
    votes: Row,
    invalid: Row,
    *,
    basis: Row,
) -> tuple[Row, Row]:
    """Keep the historical final, and reconcile all retained and duplicate locations."""
    if (
        not proposals
        or proposals.keys() != (votes.keys() | invalid.keys())
        or votes.keys() & invalid.keys()
        or not proposals.keys() <= units.keys()
        or set(localized) != set(units)
        or set(final["locations"]) != set(units)
        or not published.keys() <= final["reviewed_sha256"].keys()
        or "amendment" in final
    ):
        raise ValueError("Different passage amendment scope.")
    locations = final["locations"]
    decisions = dict(final["decisions"])
    digests = dict(final["reviewed_sha256"])
    readings = _reviewed_readings(units, localized, published, final)
    accepted: list[str] = []
    exclusions = {
        k: final["invalid"].get(k) or place.get("reason", "No independent acceptance.")
        for k, place in locations.items()
        if k not in decisions
    }
    for key, proposal in proposals.items():
        original = units[key]
        if (
            key != proposal["unit_id"]
            or proposal["draft"] is None
            or any(
                proposal.get(k) != original.get(k)
                for k in (
                    "section",
                    "classification",
                    "support",
                    "contrary",
                    "subject_ids",
                    "confidence",
                )
            )
        ):
            raise ValueError("Different evidence, subject or section for an amendment.")
        vote = votes.get(key)
        if not vote or vote["action"] != "accept":
            exclusions[key] = (
                invalid[key] if key in invalid else votes[key]["explanation"]
            )
            decisions.pop(key, None)
            digests.pop(key, None)
            continue
        refs = proposal["support"] + proposal["contrary"]
        if (
            not proposal["support"]
            or len(set(refs)) != len(refs)
            or sorted(vote["evidence_ids"]) != sorted(refs)
            or vote["reason"] != "supported"
            or vote["duplicate_of"] is not None
        ):
            raise ValueError("An accepted amendment must retain all its own evidence.")
        readings[key] = proposal
        decisions[key] = vote
        digests[key] = passage_vote.duplicate_reading_digest(proposal)
        exclusions.pop(key, None)
        accepted.append(key)
    result = final_locations(units, readings, decisions, exclusions)
    next_locations, next_published = result["locations"], result["published"]
    for key, place in next_locations.items():
        if place["action"] == "duplicate":
            place["reading_sha256"] = passage_vote.duplicate_reading_digest(
                readings[key]
            )
        if (
            key not in proposals
            and place["action"] == locations[key]["action"] == "exclude"
        ):
            next_locations[key] = place = locations[key]
        if key not in proposals and (
            locations[key] != place or published.get(key) != next_published.get(key)
        ):
            raise ValueError("Another passage or its retained destination changed.")
    if set(accepted) != (proposals.keys() & next_published.keys()):
        raise ValueError("Accepted amendment lacks its own retained destination.")
    for key, row in next_published.items():
        if digests.get(key) != passage_vote.duplicate_reading_digest(row):
            raise ValueError(
                "Visible text differs from its independently reviewed wording."
            )
    passage_vote.check_duplicate_destinations(units, next_published, next_locations)
    amended = {
        **final,
        "locations": next_locations,
        "decisions": decisions,
        "reviewed_sha256": digests,
        "invalid": {
            **{k: v for k, v in final["invalid"].items() if k not in proposals},
            **invalid,
        },
        "amendment": {
            "language": language,
            "previous_final": final,
            "basis": basis,
            "accepted": accepted,
            "decisions": votes,
            "invalid": invalid,
        },
    }
    return next_published, amended


def accepted_reading(
    key: str,
    source: Row,
    proposal: Row,
    donor_final: Row,
    current_evidence: Row,
    donor_evidence: Row,
    *,
    expected_wording: str,
    expected_evidence: str,
    reviewed_proposals: Row | None = None,
) -> tuple[Row, Row]:
    """Reuse the exact accepted wording with its verified evidence."""
    refs = source["support"] + source["contrary"]
    if not refs or len(refs) != len(set(refs)):
        raise ValueError("Missing or repeated source for a prior reading.")
    records = {ref: current_evidence[ref] for ref in refs}
    vote = donor_final["decisions"][key]
    if "reviewed_sha256" in donor_final:
        digest = passage_vote.duplicate_reading_digest(proposal)
        wording_bound = donor_final["reviewed_sha256"].get(key) == digest
    else:
        # Older reviews bind the proposal through the replayed independent request.
        audit = donor_final.get("repair", {})
        wording_bound = (
            reviewed_proposals is not None
            and reviewed_proposals.get(key) == proposal
            and key in audit.get("accepted", ())
            and vote == audit.get("decisions", {}).get(key)
        )
    if (
        source["unit_id"] != key
        or proposal["unit_id"] != key
        or source["support"] != proposal["support"]
        or source["contrary"] != proposal["contrary"]
        or donor_final["locations"][key]
        != {"action": "retain", "section": proposal["section"]}
        or canonical_sha256(proposal["draft"]) != expected_wording
        or not wording_bound
        or canonical_sha256(records) != expected_evidence
        or any(
            records[r] != donor_evidence[r]
            or any(
                records[r].get(channel) is not True
                for channel in ("web_allowed", "pdf_allowed")
            )
            for r in refs
        )
        or vote["action"] != "accept"
        or vote["reason"] != "supported"
        or vote["duplicate_of"] is not None
        or sorted(vote["evidence_ids"]) != sorted(refs)
    ):
        raise ValueError(
            "Prior decision does not bind this approved reading and evidence."
        )
    return proposal, vote
