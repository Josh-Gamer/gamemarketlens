"""SC167. Bind the one settled R5 failure and preserve the R4 English cell."""

from hashlib import sha256

from game_market_intel.research_reports.quality_pair import (
    experiment_panel_choice,
    experiment_panel_citation,
)
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CHOICE_LIMIT,
    CHOICE_TOTAL,
    CITATION_FEE,
    PRIOR_FEE,
)
from game_market_intel.storage.postgresql import evaluation_panel_citation as citation
from game_market_intel.storage.postgresql import evaluation_panel_closed as closed
from game_market_intel.storage.postgresql import evaluation_panel_replacement as sc166
from game_market_intel.storage.postgresql.evaluation_panel_history import LEDGER
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = replace_once(
    sc166.STORAGE,
    f"(singleton IN (4,5) AND protocol_hash='{CITATION}'));",
    f"""(singleton IN (4,5) AND protocol_hash='{CITATION}') OR
        (singleton=6 AND protocol_hash='{CHOICE}'));""",
)

# Keep both retired R5 enrollments. The first entered lane zero but never
# started. Its preview successor inherited three references before making
# one call. The old preview row is evidence only, regardless of its cutoff.
_RETIRED = f"""
    WHERE g.singleton=5 AND g.protocol_hash='{CITATION}'
        AND gmi.evaluation_panel_markers(g.owner_id,g.study) IS TRUE
        AND gmi.evaluation_panel_isolated(g.owner_id,g.old_study,g.old_task) IS TRUE
        AND EXISTS (SELECT 1
{sc166._EMPTY}
            AND retired.owner_id=g.owner_id AND plan.trial_id=r.trial_id
            AND retired.old_study=g.old_study AND retired.old_task=g.old_task
            AND retired.ledger_pin=g.ledger_pin
            AND retired.research_paid=g.research_paid
            AND retired.history_pin<>g.history_pin
            AND retired.projection_pin<>g.projection_pin
            AND EXISTS (SELECT FROM gmi.evaluation_panel_preview original
                WHERE original.singleton=1 AND original.old_seal=retired.seal
                  AND original.owner_id=g.owner_id AND original.ledger_pin=g.ledger_pin
                  AND original.release=g.release
                  AND original.decision=cell.doc->>'decision'
                  AND original.born BETWEEN plan.withdrawn AND r.opens))
        AND g.research_paid+{CHOICE_LIMIT}::bigint<={CHOICE_TOTAL}::bigint
        AND (SELECT count(*) FROM gmi.evaluation_tickets tickets
             JOIN gmi.evaluation_positions pos USING(ticket)
             WHERE tickets.study=g.study)=4
        AND (SELECT count(*) FROM gmi.evaluation_entries
             WHERE ticket=t.ticket)=7
        AND (SELECT count(*) FROM gmi.evaluation_positions ref
             JOIN gmi.evaluation_results done USING(operation)
             JOIN gmi.evaluation_entries skip ON skip.ticket=ref.ticket
                AND skip.position=ref.position AND skip.seq=ref.position+1
                AND skip.kind='skip' AND skip.evidence=ref.pin
                AND skip.checksum=encode(sha256(convert_to(ref.pin,'UTF8')),'hex')
             JOIN gmi.evaluation_entries prev ON prev.ticket=ref.ticket
                AND prev.seq=ref.position AND prev.head=skip.prior
             WHERE ref.ticket=t.ticket AND ref.sample=r.samples[1]
               AND ref.position BETWEEN 1 AND 3 AND ref.slot=23+ref.position
               AND ref.request IS NULL AND done.state='skipped'
               AND done.consumed=0 AND done.evidence=ref.pin
               AND skip.recorded BETWEEN a.accepted AND done.recorded
               AND done.recorded<=h.issued
               AND ref.pin=encode(sha256(convert_to(
                   'gml-cell-v5:'||t.binding||':'||(cell.doc->>'decision')||':'
                   ||ref.position::text||':'||
                   (cell.doc->'entries'->(ref.position-1)->>'review_seal'),
                   'UTF8')),'hex')
               AND NOT EXISTS (SELECT FROM gmi.evaluation_holds
                               WHERE operation=ref.operation)
               AND NOT EXISTS (SELECT FROM gmi.evaluation_postings
                               WHERE operation=ref.operation)
               AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts
                               WHERE operation=ref.operation)
               AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks
                               WHERE operation=ref.operation))=3
"""


def _observed() -> str:
    # Reuse the same single-contact, completed, settled, closed proof as
    # SC163. Skip markers occupy journal slots 2..4, never paid positions.
    head, where, tail = closed.OBSERVED.partition("    WHERE g.singleton=1")
    if not where:
        raise ValueError("Missing closed panel.")
    _, end, result = tail.partition("), addresses AS")
    if not end:
        raise ValueError("Missing closed books.")
    head = replace_once(
        head,
        "    JOIN gmi.evaluation_entries b ON",
        """    CROSS JOIN LATERAL gmi.evaluation_ordered_history(
        g.owner_id,g.old_study,g.old_task) cell(doc)
    JOIN gmi.evaluation_entries last_ref ON last_ref.ticket=t.ticket
        AND last_ref.seq=4 AND last_ref.position=3 AND last_ref.kind='skip'
    JOIN gmi.evaluation_entries b ON""",
    )
    for old, new in (
        ("v.position=1 AND v.slot=24", "v.position=4 AND v.slot=27"),
        ("b.seq=2", "b.seq=5"),
        ("b.prior=f.head", "b.prior=last_ref.head"),
        ("b.position=1", "b.position=4"),
        ("z.seq=3", "z.seq=6"),
        ("z.position=1", "z.position=4"),
        (f"x.consumed={PRIOR_FEE}", f"x.consumed={CITATION_FEE}"),
        ("e.seq=4", "e.seq=7"),
        ("e.position=1", "e.position=4"),
    ):
        head = replace_once(head, old, new)
    book = replace_once(
        closed._BOOK, "v.position=1 AND v.slot=24", "v.position=4 AND v.slot=27"
    )
    result = replace_once(result, closed._BOOK, book)
    return head + _RETIRED + end + replace_once(result, "excluded-v3", "excluded-v6")


OBSERVED = _observed()
SIGNATURE = "evaluation_citation_excluded(uuid,uuid,uuid)"
DEFINITION = replace_once(closed.DEFINITION, closed.OBSERVED, OBSERVED)
DEFINITION = replace_once(
    DEFINITION,
    "CREATE FUNCTION gmi.evaluation_panel_excluded(",
    "CREATE FUNCTION gmi.evaluation_citation_excluded(",
).replace(closed.SIGNATURE, SIGNATURE)

# Self-contained pre-upgrade read. No new object exists yet.
CLOSED = f"""EXISTS (
    SELECT FROM gmi.evaluation_panel_r2 predecessor
    JOIN gmi.evaluation_decisions stopped ON stopped.study=predecessor.study
        AND stopped.lane=-2
    CROSS JOIN LATERAL (SELECT predecessor.owner_id AS who,
        predecessor.old_study AS origin_study,predecessor.old_task AS origin_task,
        predecessor.old_study AS prior_study,predecessor.old_task AS prior_task,
        predecessor.research_paid AS expected_paid) pins
    WHERE predecessor.singleton=5 AND predecessor.seal=:seal
      AND predecessor.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
      AND stopped.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
      AND ({OBSERVED})->>'decision'=:decision
      AND predecessor.ledger_pin=({LEDGER}))"""


def link() -> str:
    sql = replace_once(sc166.link(), "SELECT 5,u,s,t,", "SELECT 6,u,s,t,")
    sql = replace_once(sql, CITATION, CHOICE)
    return replace_once(
        sql,
        "WHERE pin.owner_id=u",
        """WHERE pin.singleton=2 AND pin.owner_id=u
          AND NOT EXISTS (SELECT FROM gmi.evaluation_panel_preview old
              WHERE old.singleton=1 AND (old.study IN (s,t) OR old.ticket IN (s,t)
                OR old.seal=h OR old.history_pin=hp OR old.projection_pin=pp))""",
    )


def references() -> str:
    # The history proof can recognize both R5 domains, but only the new
    # protocol and new domain may enroll a workspace or mint markers.
    proof, anchor, gateway = sc166.references().partition(
        "CREATE OR REPLACE FUNCTION gmi.study_panel_markers("
    )
    old = "'sealed-panel-r5:'"
    new = "'sealed-panel-r6:'"
    if (
        not anchor
        or proof.count(old) != 3
        or gateway.count(old) != 6
        or gateway.count(CITATION) != 2
        or gateway.count("g.singleton=5") != 2
    ):
        raise ValueError("Unexpected marker checks.")
    proof = replace_once(
        proof,
        f"g.singleton IN (4,5) AND g.protocol_hash='{CITATION}'",
        f"""((g.singleton IN (4,5) AND g.protocol_hash='{CITATION}')
    OR (g.singleton=6 AND g.protocol_hash='{CHOICE}'))""",
    )
    proof = proof.replace(old, f"(CASE WHEN g.singleton=6 THEN {new} ELSE {old} END)")
    gateway = gateway.replace("g.singleton=5", "g.singleton=6")
    return proof + anchor + gateway.replace(CITATION, CHOICE).replace(old, new)


def custody() -> str:
    # Compare the immutable fifth closure to the separately installed pin.
    # All five retired enrollments must use the same research ledger.
    sql = replace_once(
        citation.custody(),
        f"""g.singleton=4 AND g.protocol_hash='{CITATION}'
      AND gmi.evaluation_ordered_history(who,g.old_study,g.old_task) IS NOT NULL""",
        f"""g.singleton=6 AND g.protocol_hash='{CHOICE}'
      AND EXISTS (
        SELECT FROM gmi.evaluation_panel_preview pin
        JOIN gmi.evaluation_panel_r2 retired ON retired.singleton=5
            AND retired.seal=pin.old_seal AND retired.owner_id=pin.owner_id
            AND retired.old_study=g.old_study AND retired.old_task=g.old_task
        WHERE pin.singleton=2 AND pin.release=g.release AND pin.owner_id=g.owner_id
          AND pin.ledger_pin=g.ledger_pin AND pin.decision=
            gmi.evaluation_citation_excluded(who,g.old_study,g.old_task)->>'decision'
      )""",
    )
    sql = replace_once(
        sql, "former.singleton IN (1,2,3)", "former.singleton IN (1,2,3,4,5)"
    )
    return replace_once(
        sql,
        "AND 3=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
        "AND 5=(SELECT count(*) FROM gmi.evaluation_panel_r2 former",
    )


def with_exclusion(sql: str) -> str:
    # Both readers expose the new accounting digest, never a prior R5 ballot.
    anchor = (
        "'prior_ordered',gmi.evaluation_ordered_history(p_owner,prior_study,prior_task)"
    )
    return replace_once(
        sql,
        anchor,
        anchor
        + """,
        'prior_citation',gmi.evaluation_citation_excluded(
            p_owner,prior_study,prior_task)""",
    )


def read() -> str:
    return with_exclusion(citation.read())


def prior(sql: str) -> str:
    sql = replace_once(sql, f"'{CITATION}'))", f"'{CITATION}','{CHOICE}'))")
    return replace_once(
        sql,
        f"g.singleton=5 AND g.protocol_hash='{CITATION}'",
        f"g.singleton=6 AND g.protocol_hash='{CHOICE}'",
    )


def reserve(sql: str) -> str:
    before = experiment_panel_citation.template()
    after = experiment_panel_choice.template()
    old, new = before.pop("instructions"), after.pop("instructions")
    del before["input"], after["input"]
    orig = encoded(before).replace("'", "''")
    revised = encoded(after).replace("'", "''")
    sql = replace_once(
        sql,
        f"=gmi.evaluation_citation_shape((fs_wire->>'input')::jsonb,'{orig}'::jsonb)",
        f"=gmi.evaluation_choice_shape((fs_wire->>'input')::jsonb,'{revised}'::jsonb)",
    )
    sql = replace_once(
        sql, sha256(old.encode()).hexdigest(), sha256(new.encode()).hexdigest()
    )
    sql = replace_once(sql, "Not an R5 position", "Not an R6 position")
    sql = replace_once(sql, "Changed R5 review contract", "Changed R6 review contract")
    sql = replace_once(sql, "Unregistered R5 wire", "Unregistered R6 wire")
    sql = replace_once(
        sql, "'CitationResponse')", "'CitationResponse','ChoiceResponse')"
    )
    # Keep the R4 seal proof, including the original gml-cell-v5 domain.
    cell = citation._CELL.replace("singleton=4", "singleton=5")
    return replace_once(
        sql, cell, cell.replace("singleton=5", "singleton=6").replace(CITATION, CHOICE)
    )
