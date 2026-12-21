"""Narrow reads of an independently reviewed, already paid third position."""

from game_market_intel.storage.postgresql import evaluation_cited, evaluation_transfer
from game_market_intel.storage.postgresql.evaluation_gateway import _Route
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_ROUTE = _Route(
    "retained",
    evaluation_cited._FIELDS,
    evaluation_cited._ROUTE.result,
    "",
)
RETAINED = _ROUTE.signature

# The independent reviewer works under its own read-only authority. The
# service must wait for the committed decision on the new strategy head.
_REVIEWED = """
        AND EXISTS (
            SELECT FROM gmi.evaluation_attestations att
            JOIN gmi.evaluation_entries j ON j.ticket=att.ticket AND j.head=att.prior
            WHERE att.ticket=p_task AND j.kind='strategy' AND j.position=2
              AND j.seq=2 AND att.approved<=clock_timestamp()
              AND att.xmin::text::bigint IS DISTINCT FROM
                  mod(pg_current_xact_id_if_assigned()::text::numeric,4294967296)
        )"""


def protect(sql: str) -> str:
    anchor = "WHERE x.ticket=p_task AND t.study=p_study AND t.lane=1 AND ot.lane=1"
    return replace_once(
        sql,
        anchor,
        anchor
        + """
        AND (NOT EXISTS (SELECT FROM gmi.evaluation_drafts z WHERE z.ticket=x.ticket)
          OR (true"""
        + _REVIEWED
        + "))",
    )


def gateway() -> str:
    """Retain the established authentication, deployment and dual lease fences."""
    source = evaluation_transfer.join(evaluation_cited.gateway())
    start = source.index("    SELECT ot.study")
    end = source.index("    IF NOT FOUND", start)
    frames = source[source.index("    RETURN QUERY") : end]
    frames = replace_once(frames, "p.seal=p_old", "p.seal=prior_seal")
    frames = replace_once(frames, "=p_old AND p_until", "=prior_seal AND p_until")
    frames = replace_once(frames, "t.ticket=p_origin", "t.ticket=previous_ticket")
    frames = replace_once(
        frames,
        ") SELECT s.section,s.lane,s.idx,s.info,s.body FROM rows s",
        """    UNION ALL
        SELECT 'projection',1,d.slot,jsonb_build_object(
            'scope',z.scope,'checked',z.checked,'approved',y.approved,
            'proof',z.proof,'receipt',z.receipt,'prior',z.prior,
            'checksum',encode(d.checksum,'hex')),d.content
        FROM tickets t JOIN roster r USING(study)
        JOIN gmi.evaluation_source_proposals z
          ON z.ticket=t.ticket AND z.kind='strategy'
        JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
        JOIN gmi.evaluation_projections d ON d.prior=z.prior AND d.ticket=t.ticket
          AND d.sample=r.samples[1] AND d.checksum=sha256(d.content)
    ) SELECT s.section,s.lane,s.idx,s.info,s.body FROM rows s""",
    )
    source = replace_once(
        source,
        source[start:end],
        f"""    SELECT ot.study,r.approval,p.seal,ot.ticket
      INTO STRICT original_study,approved,prior_seal,previous_ticket
    FROM gmi.evaluation_resolved() x
    JOIN gmi.evaluation_drafts sealed ON sealed.ticket=x.ticket
    JOIN gmi.evaluation_tickets t ON t.ticket=x.ticket
    JOIN gmi.evaluation_tickets ot ON ot.ticket=sealed.predecessor
    JOIN gmi.evaluation_tickets root ON root.ticket=x.original
    JOIN gmi.evaluation_plans source ON source.study=root.study
    JOIN gmi.evaluation_rosters r ON r.study=ot.study
    JOIN gmi.evaluation_plans p ON p.study=ot.study
    JOIN gmi.evaluation_leases l ON l.ticket=x.ticket
    WHERE x.ticket=p_task AND t.study=p_study AND t.lane=1 AND ot.lane=1
        AND t.binding=p_bound AND t.stopped IS NULL AND t.opens<=clock_timestamp()
        AND x.original=p_origin AND x.first_op=p_first AND x.second_op=p_second
        AND x.consent=p_consent AND x.basis=p_basis AND x.rights=p_rights
        AND x.carry=p_carry AND x.expires=p_expires
        AND p_until<=least(l.until_at,t.deadline) AND p_until>clock_timestamp()
        AND x.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
        AND source.seal=p_old AND source.owner_id=p_owner
        AND root.stopped=source.withdrawn AND r.owner_id=p_owner AND p.owner_id=p_owner
        AND ot.stopped=p.withdrawn AND r.stopped=p.withdrawn
        AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e WHERE e.ticket=ot.ticket
            AND e.checksum IS DISTINCT FROM encode(sha256(e.content),'hex'))
        {_REVIEWED}
        FOR SHARE OF ot,r,p;
{frames}""",
    )
    source = replace_once(
        source,
        "original_study uuid;",
        """original_study uuid;
    prior_seal text;
    previous_ticket uuid;""",
    )
    return source.replace("gmi.study_cited(", "gmi.study_retained(")
