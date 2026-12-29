"""One position-zero metadata projection. No connection or execution authority.

The restricted caller must independently pin the scope, original registration
seal and historical ledger, and check the current ledger in the same locked
UTC snapshot as all nine histories. It must verify full row visibility for the
study, global binding count and cross-study pointer/sample checks before use.
Filtered rows cannot attest absence. No registration payload leaves PostgreSQL.
"""

from collections.abc import Mapping, Sequence
from uuid import UUID

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    R2_LIMIT,
)
from game_market_intel.services import experiment_preview_lineage as lineage

# Keep the native uuid, uuid[], timestamptz, integer and bigint representations.
# One fixed column list drives both the statement and its exact result shape.
_ENROLLMENT = (
    "singleton owner_id old_study old_task ledger_pin study ticket seal protocol_hash "
    "release history_pin projection_pin approval deadline research_paid"
)
_ROSTER = "study owner_id trial_id approval samples review opens deadline stopped"
_TICKET = "study ticket lane binding opens deadline stopped"
_DECISION = "study request_id lane decided"
_COLUMNS = (
    ("enrollment", "g4", _ENROLLMENT),
    ("plan", "p4", "study owner_id trial_id seal deadline withdrawn"),
    ("roster", "r4", _ROSTER),
    ("markers", "mr", "study first_ticket second_ticket installed"),
    ("first", "t1", _TICKET),
    ("second", "t2", _TICKET),
    ("registration", "t0", _TICKET),
    ("permit", "permit", _DECISION),
    ("stop", "withdrawal", _DECISION),
    (
        "queue",
        "q",
        "operation_id owner_user_id kind state created_at deadline finished_at",
    ),
    ("admit", "admit", "ticket operation reason exposure checked"),
    (
        "counts",
        "totals",
        "study binding_uses tickets risk_checks starts leases entries positions "
        "holds contacts results postings",
    ),
    (
        "preview",
        "pv",
        "singleton owner_id study ticket seal release history_pin projection_pin "
        "ledger_pin old_seal decision born cutoff",
    ),
    ("successor", "g5", _ENROLLMENT),
    ("successor_roster", "r5", _ROSTER),
)
_SELECT = ",\n    ".join(
    f"{alias}.{name} AS {group}__{name}"
    for group, alias, names in _COLUMNS
    for name in names.split()
)
_KEYS = frozenset(
    f"{group}__{name}" for group, _, names in _COLUMNS for name in names.split()
) | {"marker__matches"}

# Entries, positions, leases and risk checks are counted for all three
# tickets below. Check the remaining inactive-pointer relations by key only.
_INACTIVE = "\n    ".join(
    f"AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_{name} a "
    "WHERE a.ticket IN (t1.ticket,t2.ticket))"
    for name in (
        "drafts",
        "prefixes",
        "attestations",
        "transfers",
        "projections",
        "source_proposals",
        "comparison_tasks",
    )
)

# The roster, pointers and windows can agree with each other at a wrong time.
# Compare them against the original sealed order and its independent mandate.
# No registration fields beyond the existing metadata enter the result.
_REGISTRATION = """
    g4.approval=r4.approval AND g4.deadline>r4.opens AND g4.deadline<=p4.deadline
    AND r4.trial_id=p4.trial_id AND r4.deadline=p4.deadline
    AND r4.day_receipt IS NOT DISTINCT FROM p4.day_receipt
    AND cardinality(r4.samples)=2
    AND EXISTS (SELECT 1 FROM gmi.evaluation_mandates m
        JOIN gmi.evaluation_decisions d ON d.study=m.study AND d.lane=-1
        WHERE m.study=p4.study AND m.owner_id=p4.owner_id AND m.trial_id=p4.trial_id
            AND m.seal=p4.seal AND m.scope=p4.scope AND m.deadline=p4.deadline
            AND m.budget=r4.budget
            AND m.budget#>>'{daily,receipt}' IS NOT DISTINCT FROM p4.day_receipt
            AND d.decided<=saved.registered AND saved.registered<=mr.installed)
    AND saved.doc->>'version'='paired-continuation-v1'
    AND saved.doc->>'scope'=p4.scope AND saved.doc->'budget'=r4.budget
    AND (saved.doc#>>'{order,opens}')::timestamptz=r4.opens
    AND (saved.doc#>>'{order,closes}')::timestamptz=r4.deadline
"""

# Pointer hashes, installation and ticket identities also pass verify_lineage.
_MARKERS = """
    saved.doc#>>'{continuation,ticket}'=mr.first_ticket::text
    AND saved.doc#>>'{order,rules,study}'=g4.study::text
    AND saved.doc#>>'{order,rules,review_protocol}'=g4.protocol_hash
    AND saved.doc#>>'{order,owner}'=g4.owner_id::text
    AND saved.doc#>>'{order,approval}'=r4.approval
    AND saved.doc->>'trial'=r4.trial_id::text
    AND saved.doc->>'deployment'=g4.release
    AND CASE WHEN jsonb_typeof(saved.doc#>'{order,selections}')='array'
        THEN jsonb_array_length(saved.doc#>'{order,selections}')=2 ELSE false END
    AND saved.doc#>>'{order,selections,0,sample}'=r4.samples[1]::text
    AND saved.doc#>>'{order,selections,1,sample}'=r4.samples[2]::text
    AND duration.seconds BETWEEN 1 AND 10800
    AND t1.deadline=least(r4.deadline,r4.opens+duration.seconds*interval '1 second')
    AND t2.deadline=t1.deadline
    AND (SELECT count(*) FROM gmi.evaluation_source_windows w WHERE w.study=g4.study)=2
    AND (SELECT count(*) FROM gmi.evaluation_source_windows w
        WHERE w.study=g4.study AND w.owner_id=g4.owner_id AND w.trial_id=r4.trial_id
            AND w.approval=r4.approval AND w.opens=r4.opens AND w.stopped_at=r4.opens
            AND w.activated_at IS NULL AND w.deadline=t1.deadline
            AND ((w.sample=r4.samples[1]
                    AND w.target=saved.doc#>>'{order,selections,0,target}')
              OR (w.sample=r4.samples[2]
                    AND w.target=saved.doc#>>'{order,selections,1,target}')))=2
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_decisions d
        WHERE d.study=g4.study AND d.lane>0)
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_source_plan v
        WHERE v.sample IN (r4.samples[1],r4.samples[2]))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_positions v
        WHERE (v.sample IN (r4.samples[1],r4.samples[2])
            AND (v.ticket<>g4.ticket OR v.slot<24))
           OR v.operation IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.model_queue a
        WHERE a.operation_id IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.source_turns a
        WHERE a.operation_id IN (t1.ticket,t2.ticket))
"""

# Count the full fourth study independently of the joins for closed pointers
# and the admission. Check pointer and sample reuse outside the study too.
PROJECTION = f"""
WITH enrolled AS MATERIALIZED (
    SELECT {", ".join(_ENROLLMENT.split())}
    FROM gmi.evaluation_panel_r2
    WHERE singleton IN (4,5) AND owner_id=:owner AND old_study=:old_study
        AND old_task=:old_task AND ledger_pin=:ledger_pin
), tickets AS MATERIALIZED (
    SELECT t.ticket FROM gmi.evaluation_tickets t
    JOIN enrolled g ON g.singleton=4 AND g.study=t.study
), positions AS MATERIALIZED (
    SELECT v.operation FROM gmi.evaluation_positions v JOIN tickets USING(ticket)
), registration AS MATERIALIZED (
    SELECT g.study,k.registered, CASE WHEN encode(sha256(k.packet),'hex')=g.seal
        THEN convert_from(k.packet,'UTF8')::jsonb END AS doc
    FROM enrolled g
    JOIN gmi.evaluation_plans p ON p.study=g.study AND p.owner_id=g.owner_id
        AND p.seal=g.seal
    JOIN gmi.evaluation_panel_preview x ON x.singleton=1 AND x.old_seal=g.seal
        AND x.owner_id=g.owner_id AND x.ledger_pin=g.ledger_pin
    JOIN gmi.evaluation_packets k ON k.study=g.study
    WHERE g.singleton=4 AND g.seal=:fourth_seal
)
SELECT
    (g4.protocol_hash='{CITATION}' AND r4.review={R2_LIMIT}
    AND {_REGISTRATION}
    AND {_MARKERS}
    {_INACTIVE}) IS TRUE AS marker__matches,
    {_SELECT}
FROM enrolled g4
JOIN registration saved ON saved.study=g4.study
CROSS JOIN LATERAL (
    SELECT CASE WHEN jsonb_typeof(saved.doc#>'{{order,rules,max_seconds}}')='number'
        AND saved.doc#>>'{{order,rules,max_seconds}}' ~ '^[1-9][0-9]{{0,4}}$'
        THEN (saved.doc#>>'{{order,rules,max_seconds}}')::integer END AS seconds
) duration
JOIN enrolled g5 ON g5.singleton=5
JOIN gmi.evaluation_plans p4 ON p4.study=g4.study AND p4.owner_id=g4.owner_id
JOIN gmi.evaluation_rosters r4 ON r4.study=g4.study AND r4.owner_id=g4.owner_id
JOIN gmi.evaluation_rosters r5 ON r5.study=g5.study AND r5.owner_id=g5.owner_id
JOIN gmi.evaluation_panel_marker_receipts mr ON mr.study=g4.study
JOIN gmi.evaluation_tickets t1 ON t1.study=g4.study AND t1.lane=1
JOIN gmi.evaluation_tickets t2 ON t2.study=g4.study AND t2.lane=2
JOIN gmi.evaluation_tickets t0 ON t0.study=g4.study AND t0.lane=0
JOIN gmi.evaluation_decisions permit ON permit.study=g4.study AND permit.lane=0
JOIN gmi.evaluation_decisions withdrawal
    ON withdrawal.study=g4.study AND withdrawal.lane=-2
JOIN gmi.model_queue q ON q.operation_id=t0.ticket AND q.kind='experiment'
    AND q.owner_user_id=g4.owner_id
JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t0.ticket AND admit.reason='admit'
JOIN gmi.evaluation_panel_preview pv ON pv.singleton=1
    AND pv.owner_id=g4.owner_id AND pv.ledger_pin=g4.ledger_pin
CROSS JOIN LATERAL (
    SELECT g4.study,
        (SELECT count(t.ticket) FROM gmi.evaluation_tickets t
            WHERE t.binding=t0.binding) AS binding_uses,
        (SELECT count(ticket) FROM tickets) AS tickets,
        (SELECT count(k.ticket) FROM gmi.evaluation_risk_checks k
            JOIN tickets USING(ticket)) AS risk_checks,
        (SELECT count(s.ticket) FROM gmi.evaluation_panel_starts s
            JOIN tickets USING(ticket)) AS starts,
        (SELECT count(l.ticket) FROM gmi.evaluation_leases l
            JOIN tickets USING(ticket)) AS leases,
        (SELECT count(e.ticket) FROM gmi.evaluation_entries e
            JOIN tickets USING(ticket)) AS entries,
        (SELECT count(operation) FROM positions) AS positions,
        (SELECT count(h.operation) FROM gmi.evaluation_holds h
            JOIN positions USING(operation)) AS holds,
        (SELECT count(c.operation) FROM gmi.evaluation_contacts c
            JOIN positions USING(operation)) AS contacts,
        (SELECT count(x.operation) FROM gmi.evaluation_results x
            JOIN positions USING(operation)) AS results,
        (SELECT count(b.operation) FROM gmi.evaluation_postings b
            JOIN positions USING(operation)) AS postings
) totals
WHERE g4.singleton=4
"""


def project(
    rows: Sequence[Mapping[str, object]],
    *,
    owner: UUID,
    old_study: UUID,
    old_task: UUID,
    ledger_pin: str,
    fourth_seal: str,
) -> lineage.FourthEvidence:
    """Decode one restricted result. Only verify_preview validates the full chain."""
    if len(rows) != 1:
        raise ValueError("Missing or repeated fourth history.")
    row = rows[0]
    if len(row) != len(_KEYS) or set(row) != _KEYS:
        raise ValueError("Unexpected fourth history columns.")
    if row["marker__matches"] is not True:
        raise ValueError("Unconfirmed fourth source markers.")
    records: dict[str, object] = {}
    for group, _, names in _COLUMNS:
        record = {key: row[f"{group}__{key}"] for key in names.split()}
        if group in ("roster", "successor_roster"):
            samples = record["samples"]
            if type(samples) is not list or len(samples) != 2:
                raise ValueError("Unexpected fourth history sample array.")
            record["samples"] = tuple(samples)
        records[group] = record
    records["pointers"] = (records.pop("first"), records.pop("second"))
    proof = lineage.FourthEvidence.model_validate(records)
    seals = (proof.enrollment.seal, proof.plan.seal, proof.preview.old_seal)
    if seals != (fourth_seal,) * 3:
        raise ValueError("Different fourth registration seal.")
    for link, n in ((proof.enrollment, 4), (proof.successor, 5)):
        if (
            link.singleton != n
            or link.owner_id != owner
            or link.old_study != old_study
            or link.old_task != old_task
            or link.ledger_pin != ledger_pin
        ):
            raise ValueError("Foreign fourth history.")
    if (proof.preview.owner_id, proof.preview.ledger_pin) != (owner, ledger_pin):
        raise ValueError("Foreign fourth history.")
    return proof


def verify_preview(
    history: tuple[lineage.Panel, ...],
    anchors: tuple[lineage.Anchor, ...],
    rows: Sequence[Mapping[str, object]],
    *,
    owner: UUID,
    old_study: UUID,
    old_task: UUID,
    ledger_pin: str,
    fourth_seal: str,
) -> lineage.Exclusion:
    """Position zero accepts independent anchors only for the other generations."""
    expected = (3, 5, 6, 7, 8, 9, 10, 11)
    if (
        type(anchors) is not tuple
        or any(type(item) is not lineage.Anchor for item in anchors)
        or tuple(item.singleton for item in anchors) != expected
    ):
        raise ValueError("Unexpected preview anchors.")
    fourth = project(
        rows,
        owner=owner,
        old_study=old_study,
        old_task=old_task,
        ledger_pin=ledger_pin,
        fourth_seal=fourth_seal,
    )
    return lineage.verify_lineage(history, (anchors[0], fourth, *anchors[1:]))
