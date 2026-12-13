"""Restricted, owner-scoped statement. No connection, grants or credentials.

Only for authorized independent readback, inside a UTC read-only transaction.
Never return a provider identifier, confirmation ticket or review text.
"""

PROJECTION = """
SELECT jsonb_build_object(
    'study',t.study,'owner',t.owner_id,'approval',t.approval,
    'sample',v.sample,'operation',v.operation,'slot',v.slot,'pin',v.pin,
    'request',v.request,'issued',h.issued,'dispatched',h.dispatched,
    'response',encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
    'state',x.state,'consumed',x.consumed,'evidence',x.evidence,'bill',x.bill,
    'postings',coalesce((SELECT jsonb_agg(to_jsonb(p)-'operation'
        ORDER BY CASE p.reason WHEN 'reserve' THEN 0 ELSE 1 END)
        FROM gmi.evaluation_postings p WHERE p.operation=v.operation),'[]'::jsonb)
) AS record
FROM gmi.evaluation_rosters t
JOIN gmi.evaluation_tickets w USING(study)
JOIN gmi.evaluation_positions v USING(ticket)
LEFT JOIN gmi.evaluation_holds h USING(operation)
LEFT JOIN gmi.evaluation_results x USING(operation)
WHERE t.study=:study AND t.owner_id=:owner AND t.approval=:approval
    AND (h.operation IS NOT NULL OR x.operation IS NOT NULL)
ORDER BY (w.lane=0),w.lane,v.position
"""
