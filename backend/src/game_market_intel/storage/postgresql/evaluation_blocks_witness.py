"""SC171. Verify a non-executing structural witness inside the preview gate."""

from hashlib import sha256

from game_market_intel.research_reports.quality_pair import experiment_panel_blocks
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# No content, URLs, ballots or review text. The redacted support labels preserve
# only within-packet intersections. The ordered shape helper verifies the actual
# rubric and paragraph labels, language order, and empty-side structure.
_PROJECTION = """
        IF (v_doc-ARRAY['packet','language','rubric','left','right']='{}'
            AND v_doc->>'language'=
                (ARRAY['en','zh-CN','zh-TW'])[(v_pos-1)/3%3+1]
            AND jsonb_array_length(v_doc->'rubric')>0
            AND jsonb_array_length(v_doc->'left')+
                jsonb_array_length(v_doc->'right')>0
            AND NOT EXISTS (
                WITH rubric AS (
                    SELECT jsonb_array_elements(v_doc->'rubric') AS u
                ), editions AS (
                    SELECT jsonb_array_elements(v_doc->'left') AS ed
                    UNION ALL SELECT jsonb_array_elements(v_doc->'right')
                ), sections AS (
                    SELECT jsonb_array_elements(ed->'sections') AS sec FROM editions
                ), paragraphs AS (
                    SELECT jsonb_array_elements(sec->'paragraphs') AS p FROM sections
                )
                SELECT FROM rubric WHERE (u-ARRAY['id','supporting','contrary']='{}'
                    AND u->'contrary' IN ('[]','["C"]')
                    AND jsonb_typeof(u->'supporting')='array') IS NOT TRUE
                UNION ALL SELECT FROM editions
                    WHERE ed-ARRAY['language','sections']<>'{}'
                UNION ALL SELECT FROM sections WHERE sec-'paragraphs'<>'{}'
                UNION ALL SELECT FROM paragraphs
                    WHERE (p-ARRAY['id','supporting']='{}'
                      AND jsonb_typeof(p->'supporting')='array') IS NOT TRUE
                UNION ALL SELECT FROM (
                    SELECT u->'supporting' AS labels FROM rubric
                    UNION ALL SELECT p->'supporting' FROM paragraphs
                ) refs CROSS JOIN LATERAL jsonb_array_elements(labels) s(label)
                WHERE (jsonb_typeof(label)='string'
                   AND label#>>'{}' ~ '^S[1-9][0-9]{0,5}$') IS NOT TRUE
            )) IS NOT TRUE
        THEN RAISE EXCEPTION 'Invalid structural projection' USING ERRCODE='B1713';
        END IF;
"""

# Match the preflight's first pair of opposing assignments. A self-consistent
# schema from another side, position or ticket must still fail. All digest
# inputs here are compact ASCII arrays, never the original packet or votes.
_BINDING = """
        IF v_side=1 THEN
            v_seeds := ARRAY[NULL,NULL]::text[];
            FOR probe IN 0..127 LOOP
                v_nonce := encode(sha256(convert_to(
                    '["size-only","'||p_task||'",'||v_pos||','||probe||']',
                    'UTF8')),'hex');
                v_slot := 2-get_byte(sha256(convert_to(
                    '["side-v1","'||v_nonce||'"]','UTF8')),0)%2;
                v_seeds[v_slot] := v_nonce;
                EXIT WHEN v_seeds[1] IS NOT NULL AND v_seeds[2] IS NOT NULL;
            END LOOP;
            v_sources := (v_item->>'sources')::integer;
        END IF;
        v_packet := left(encode(sha256(convert_to(
            '["blind-v1","'||v_seeds[v_side]||'",'||
            (v_sources+jsonb_array_length(v_doc->'rubric')+1)||']',
            'UTF8')),'hex'),20);
        v_op := v_wire#>>'{metadata,gml_operation_id}';
        v_hash := v_wire#>>'{metadata,gml_request_sha256}';
        IF (v_item->'sources'=to_jsonb(v_sources)
            AND v_doc->>'packet'=v_packet
            AND v_op ~ ('^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-'
                ||'[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
            AND v_hash ~ '^[0-9a-f]{64}$' AND v_hash<>repeat('0',64)
            AND NOT v_hash=ANY(v_hashes)
            AND v_wire->'metadata'=jsonb_build_object('gml_operation_id',v_op,
                'gml_stage','synthesis','gml_request_sha256',v_hash)
            AND CASE WHEN v_side=1 THEN NOT v_op=ANY(v_ops)
                     ELSE v_op=v_ops[v_pos-v_first+1] END) IS NOT TRUE
        THEN RAISE EXCEPTION 'Invalid preview binding' USING ERRCODE='B1713';
        END IF;
        IF v_side=1 THEN v_ops := array_append(v_ops,v_op); END IF;
        v_hashes := array_append(v_hashes,v_hash);
"""

# jsonb equality checks structure and array order but loses object order. Use
# json from the wire for the SDK field list, first-use definition numbering and
# object properties. Compare the latter with the independently verified arrays.
_ORDER = """
        v_schema := v_raw#>'{text,format,schema}';
        IF ARRAY(SELECT json_object_keys(v_raw))<>@wire_keys@
           OR ARRAY(SELECT json_object_keys(v_raw#>'{text,format}'))<>@form_keys@
           OR ARRAY(SELECT json_object_keys(v_raw->'metadata'))<>
              ARRAY['gml_operation_id','gml_stage','gml_request_sha256']
           OR ARRAY(SELECT json_object_keys(v_raw->'reasoning'))<>@reason_keys@
           OR EXISTS (
               WITH defs AS (
                   SELECT * FROM json_each(v_schema->'$defs')
                       WITH ORDINALITY AS d(label,node,idx)
               ), nodes AS (
                   SELECT v_schema AS node
                   UNION ALL SELECT value FROM json_each(v_schema->'properties')
                   UNION ALL SELECT node FROM defs
                   UNION ALL SELECT opt FROM defs CROSS JOIN LATERAL
                       json_array_elements(node->'anyOf') b(opt)
               )
               SELECT FROM defs WHERE label<>'V'||idx
               UNION ALL SELECT FROM nodes
               WHERE (node->>'type'='object' AND
                   ARRAY(SELECT json_object_keys(node->'properties'))<>
                   ARRAY(SELECT json_array_elements_text(node->'required')))
                   OR ARRAY(SELECT json_object_keys(node))<>CASE
                     WHEN node->'$defs' IS NOT NULL THEN ARRAY['type','properties',
                         'required','additionalProperties','$defs']
                     WHEN node->'anyOf' IS NOT NULL THEN ARRAY['anyOf']
                     WHEN node->>'type'='object' THEN ARRAY['type','properties',
                         'required','additionalProperties']
                     WHEN node->>'type'='array' THEN ARRAY['type','minItems',
                         'maxItems','items']
                     WHEN node->'enum' IS NOT NULL THEN ARRAY['type','enum']
                     WHEN node->'maxLength' IS NOT NULL THEN ARRAY['type',
                         'minLength','maxLength','pattern']
                     WHEN node->'minLength' IS NOT NULL THEN ARRAY['type',
                         'pattern','minLength']
                     ELSE ARRAY['type','pattern'] END
           )
        THEN RAISE EXCEPTION 'Invalid preview order' USING ERRCODE='B1715';
        END IF;
"""

_VERIFY = """
    IF blocks_witness IS NOT NULL THEN
    DECLARE
        v_header jsonb := '{}'; v_candidates json; v_key text; v_part json;
        v_count int := 0; v_pos int; v_side int; v_slot int; v_sources int;
        v_item jsonb; v_doc jsonb; v_raw json; v_wire jsonb; v_schema json;
        v_seeds text[]; v_nonce text; v_packet text; v_op text; v_hash text;
        v_ops text[] := '{}'; v_hashes text[] := '{}';
        v_first int; v_size int; v_largest int := 0;
    BEGIN
        IF blocks_witness IS NOT JSON OBJECT WITH UNIQUE KEYS
        THEN RAISE EXCEPTION 'Invalid preview document' USING ERRCODE='B1711';
        END IF;
        FOR v_key,v_part IN SELECT * FROM json_each(blocks_witness::json) LOOP
            IF v_key='candidates' THEN v_candidates := v_part;
            ELSE v_header := v_header||jsonb_build_object(v_key,v_part);
            END IF;
        END LOOP;
        IF v_header-'first'<>'{"version":"independent-panel-v6d","format":"@format@",
            "sdk":"2.54.0","limit":524288}'::jsonb
           OR ((v_header->'first')::text ~ '^[1-9][0-9]?$') IS NOT TRUE
           OR json_typeof(v_candidates) IS DISTINCT FROM 'array'
        THEN RAISE EXCEPTION 'Invalid preview profile' USING ERRCODE='B1711';
        END IF;
        v_first := (v_header->>'first')::int;
        IF v_first NOT BETWEEN 4 AND 34 OR (v_first-4)%3<>0
        THEN RAISE EXCEPTION 'Invalid preview unit' USING ERRCODE='B1711';
        END IF;
        FOR v_part IN SELECT json_array_elements(v_candidates) LOOP
            v_pos := v_first+v_count/2;
            v_side := 1+v_count%2;
            v_count := v_count+1;
            v_item := v_part::jsonb;
            IF (v_count<=6 AND v_item-ARRAY['pos','side','sources','doc',
                'wire','input_bytes','size']='{}'
                AND v_item->'pos'=to_jsonb(v_pos)
                AND v_item->>'side'=(ARRAY['left','right'])[v_side]
                AND (v_item->'sources')::text ~ '^[1-9][0-9]{0,5}$'
                AND jsonb_typeof(v_item->'doc')='object'
                AND jsonb_typeof(v_item->'wire')='object') IS NOT TRUE
            THEN RAISE EXCEPTION 'Invalid preview pair' USING ERRCODE='B1712';
            END IF;
            v_doc := v_item->'doc';
            v_wire := v_item->'wire';
            v_raw := v_part->'wire';
            -- input_bytes includes the two quotes for the SDK string.
            IF ((v_item->'input_bytes')::text ~ '^[1-9][0-9]{0,5}$'
                AND v_wire->'input'='""'::jsonb) IS NOT TRUE
            THEN RAISE EXCEPTION 'Invalid preview size' USING ERRCODE='B1716';
            END IF;
            v_size := octet_length(convert_to(v_raw::text,'UTF8'))-2
                +(v_item->>'input_bytes')::int;
            IF v_size>524288 OR v_item->'size' IS DISTINCT FROM to_jsonb(v_size)
               OR (v_item->>'input_bytes')::int<octet_length((v_part->'doc')::text)
            THEN RAISE EXCEPTION 'Invalid preview size' USING ERRCODE='B1716';
            END IF;
            v_largest := greatest(v_largest,v_size);
@projection@
@binding@
            IF (encode(sha256(convert_to(v_wire->>'instructions','UTF8')),'hex')
                    ='@instructions@'
                AND v_wire-ARRAY['metadata','instructions','input']=
                    gmi.evaluation_blocks_shape(v_doc,'@template@'::jsonb))
                IS NOT TRUE
            THEN RAISE EXCEPTION 'Invalid preview contract' USING ERRCODE='B1714';
            END IF;
@order@
        END LOOP;
        IF v_count<>6 OR cardinality(v_ops)<>3 OR cardinality(v_hashes)<>6
        THEN RAISE EXCEPTION 'Incomplete preview' USING ERRCODE='B1712';
        END IF;
        RETURN QUERY SELECT 'blocks_verified'::text,v_first,6,
            jsonb_build_object('size',v_largest,'binding',
                encode(sha256(convert_to(blocks_witness,'UTF8')),'hex')),NULL::bytea;
    EXCEPTION WHEN data_exception THEN
        RAISE EXCEPTION 'Malformed preview' USING ERRCODE='B1711';
    END;
    END IF;
"""

_START = """
    IF octet_length(p_projection)>64 THEN
        IF p_bodies IS NOT FALSE OR octet_length(p_projection)>6*(524288+1024)+1024
           OR substr(p_projection,65,1)<>chr(10)
        THEN RAISE EXCEPTION 'Invalid preview extension' USING ERRCODE='B1711';
        END IF;
        blocks_witness := substr(p_projection,66);
        p_projection := left(p_projection,64);
    END IF;
"""


def bind(sql: str) -> str:
    """Keep the original ACL, transaction, enrollment lock and terminal fences."""
    base = experiment_panel_blocks.template()
    keys = sorted([*base, "metadata"])
    fields = [*base["text"]["format"], "schema"]
    prompt = base.pop("instructions")
    del base["input"]
    verify = _VERIFY
    for old, new in (
        ("@projection@", _PROJECTION),
        ("@binding@", _BINDING),
        ("@order@", _ORDER),
        ("@wire_keys@", f"ARRAY{keys!r}"),
        ("@form_keys@", f"ARRAY{fields!r}"),
        ("@reason_keys@", f"ARRAY{list(base['reasoning'])!r}"),
        ("@template@", encoded(base).replace("'", "''")),
        ("@instructions@", sha256(prompt.encode()).hexdigest()),
        ("@format@", experiment_panel_blocks.FORMAT_PIN),
    ):
        verify = replace_once(verify, old, new)
    sql = replace_once(
        sql, "AS $preview$\nBEGIN", "AS $preview$\nDECLARE blocks_witness text;\nBEGIN"
    )
    start = "THEN RAISE EXCEPTION 'Independent preview required'; END IF;"
    end = "    IF n<>50 THEN RAISE EXCEPTION 'Incomplete research statement'; END IF;"
    sql = replace_once(sql, start, start + _START)
    # The original permission, shared lock and four-contact closure precede
    # both paths. A unit checks the same pinned deadline without replaying the
    # snapshots. The plain pin still obtains the one final historical readback.
    history = "    SELECT g.old_study,g.old_task,pin.cutoff,g.research_paid,"
    sql = replace_once(sql, history, "    IF blocks_witness IS NULL THEN\n" + history)
    cutoff = """
    ELSE
        SELECT pin.cutoff INTO STRICT cutoff
        FROM gmi.evaluation_panel_preview pin
        WHERE pin.singleton=6 AND pin.owner_id=p_owner AND pin.study=p_study
          AND pin.ticket=p_task AND pin.seal=p_seal AND pin.release=p_release
          AND pin.history_pin=p_history AND pin.projection_pin=p_projection
          AND pin.ledger_pin=p_ledger;
    END IF;
"""
    return replace_once(sql, end, end + cutoff + verify)
