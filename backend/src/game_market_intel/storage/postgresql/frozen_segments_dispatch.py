"""SC161. Admit one new second-lane review on the sealed seven-position prefix.

These transforms apply to the checked SC160 function bodies. The immutable
request is checked before insertion and reservation. Dispatch still requires
that exact entry, its checksum, the current lease and the original ledger.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_segments import (
    SEGMENT_REVIEW,
)
from game_market_intel.storage.postgresql import third_recovery_upgrade
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def opening(sql: str) -> str:
    """Price slot eight at case linkage, before the second ticket exists."""
    earlier = third_recovery_upgrade._third("wire")
    for old, new, suffix in (
        ("4", "8", " WHEN"),
        (f"{charges()[3]}::bigint", f"{charges()[7]}::bigint", ""),
    ):
        sql = replace_once(
            sql,
            f"CASE WHEN {earlier} THEN {old}{suffix}",
            f"CASE WHEN ((wire ? 'frozen') IS TRUE) THEN {new} "
            f"WHEN {earlier} THEN {old}{suffix}",
        )
    return sql


def enter(sql: str) -> str:
    """Keep the full first-lane proof, existing panel and all admission gates."""
    earlier = f"WHEN k=2 AND {third_recovery_upgrade._third('packet')} THEN 4"
    sql = replace_once(
        sql,
        "k:=approved.lane;",
        f"""k:=approved.lane;
    IF ((packet ? 'frozen') IS TRUE) AND (
        k NOT IN (0,2) OR n<>2 OR NOT {third_recovery_upgrade._third("packet")}
        OR jsonb_typeof(packet#>'{{continuation,sealed}}') IS DISTINCT FROM 'object'
        OR packet#>>'{{frozen,version}}' IS DISTINCT FROM 'frozen-comparison-v1'
        OR packet#>>'{{frozen,protocol}}' IS DISTINCT FROM '{SEGMENT_REVIEW}'
        OR NOT EXISTS (
            SELECT FROM gmi.evaluation_tickets root
            JOIN gmi.evaluation_drafts d ON d.ticket=root.ticket AND d.frozen_retry
            WHERE root.study=study_id AND root.lane=1 AND root.stopped=d.approved
              AND d.expires=plan.deadline))
    THEN RAISE EXCEPTION 'Missing frozen comparison link'; END IF;""",
    )
    sql = replace_once(
        sql,
        earlier,
        f"WHEN k=2 AND ((packet ? 'frozen') IS TRUE) THEN 8 {earlier}",
    )
    return replace_once(
        sql,
        f"WHEN 4 THEN {charges()[3]} WHEN 12",
        f"WHEN 4 THEN {charges()[3]} WHEN 8 THEN {charges()[7]} WHEN 12",
    )


# Current registration is net of historical spend. Only the 8–10 phase
# needs the earlier invalid charge. An absent or ambiguous debit cannot
# be treated as zero, even when the first slot of the new lane is priced.
_PHASE = """
    IF subject=roster.samples[2] AND period.lo=8 AND EXISTS (
        SELECT FROM gmi.evaluation_tickets root
        JOIN gmi.evaluation_drafts d ON d.ticket=root.ticket AND d.frozen_retry
        WHERE root.study=study_id AND root.lane=1 AND root.stopped=d.approved)
    THEN
        SELECT section+x.consumed INTO STRICT section
        FROM gmi.evaluation_packets k
        JOIN gmi.evaluation_plans p ON p.study=k.study AND p.owner_id=who
            AND p.trial_id=roster.trial_id AND p.withdrawn IS NULL
            AND p.deadline>clock_timestamp() AND p.seal=encode(sha256(k.packet),'hex')
        CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb
            ->'frozen' pin OFFSET 0) ref
        JOIN gmi.evaluation_tickets old ON old.ticket=(ref.pin->>'ticket')::uuid
            AND old.study=(ref.pin->>'study')::uuid AND old.lane=2
            AND old.stopped IS NOT NULL
        JOIN gmi.evaluation_plans src ON src.study=old.study AND src.owner_id=who
            AND src.trial_id=p.trial_id AND src.seal=ref.pin->>'seal'
            AND src.withdrawn<=roster.opens
        JOIN gmi.evaluation_positions v ON v.ticket=old.ticket
            AND v.operation=(ref.pin->>'failed')::uuid AND v.slot=8 AND v.position=8
            AND v.sample=(ref.pin->>'sample')::uuid
        JOIN gmi.evaluation_results x ON x.operation=v.operation AND x.state='invalid'
            AND x.consumed>0 AND to_jsonb(x.consumed)=ref.pin#>'{amounts,4}'
        JOIN gmi.evaluation_postings debit ON debit.operation=x.operation
            AND debit.reason='settle' AND debit.spent_change=x.consumed
        WHERE k.study=study_id;
    END IF;
    """


def within(sql: str) -> str:
    anchor = "RETURN (due <="
    return replace_once(sql, anchor, _PHASE + anchor)


# Bind the retry to the same material. Claim versions, study and sample IDs
# stay outside the exported review input. The new schema and fixed prompt,
# segment map and request metadata are the only wire differences allowed.
_RETRY = """
        IF step=8 AND NOT EXISTS (
            SELECT FROM gmi.evaluation_positions v
            JOIN gmi.evaluation_entries e ON e.ticket=v.ticket AND e.kind='request'
                AND e.position=v.position AND e.checksum=v.request AND e.evidence=v.pin
            JOIN gmi.evaluation_results x ON x.operation=v.operation
                AND x.state='invalid'
            CROSS JOIN LATERAL (SELECT convert_from(e.content,'UTF8')::jsonb
                ->'envelope' original OFFSET 0) saved
            WHERE v.operation=(transfer->>'failed')::uuid AND v.operation<>op
              AND v.ticket=(transfer->>'ticket')::uuid AND v.position=8 AND v.slot=8
              AND v.sample=(transfer->>'sample')::uuid AND v.request<>request_hash
              AND encode(sha256(e.content),'hex')=v.request
              AND original#>>'{metadata,gml_operation_id}'=v.operation::text
              AND original#>>'{metadata,gml_request_sha256}'
                    <>fs_wire#>>'{metadata,gml_request_sha256}'
              AND (original->>'input') IS JSON OBJECT WITH UNIQUE KEYS
              AND (original->>'input')::jsonb=material-'segments'
              AND original-'input'-'instructions'
                    #- '{metadata,gml_operation_id}' #- '{metadata,gml_request_sha256}'
                    #- '{text,format,name}' #- '{text,format,schema}'
                = fs_wire-'input'-'instructions'
                    #- '{metadata,gml_operation_id}' #- '{metadata,gml_request_sha256}'
                    #- '{text,format,name}' #- '{text,format,schema}'
        ) THEN RAISE EXCEPTION 'Changed frozen review material'; END IF;
"""


# The application reconstructs each label and complete schema from the
# signed graph. The database separately binds ordered targets, evidence
# roles and checked IDs to the exact schema offered for this step.
_SEGMENTS = """
        IF jsonb_typeof(material->'targets') IS DISTINCT FROM 'array'
           OR jsonb_array_length(material->'targets') NOT BETWEEN 1 AND 144
           OR material->'targets' IS DISTINCT FROM (
              SELECT jsonb_agg(g.item->'unit_id' ORDER BY g.i)
              FROM jsonb_array_elements(material->'segments') WITH ORDINALITY g(item,i)
              HAVING count(*)=count(DISTINCT g.item->>'unit_id'))
        THEN RAISE EXCEPTION 'Different frozen review scope'; END IF;
        variants:=CASE WHEN jsonb_array_length(material->'targets')=1
            THEN jsonb_build_array(choices->'items')
            ELSE choices#>'{items,anyOf}' END;
        IF jsonb_array_length(variants) IS DISTINCT FROM
              jsonb_array_length(material->'targets')
           OR NOT EXISTS (
             SELECT FROM jsonb_array_elements(material->'segments')
                 WITH ORDINALITY g(item,i)
             JOIN jsonb_array_elements(material->'claims') c(claim)
                ON claim#>'{link,unit_id}'=g.item->'unit_id'
             CROSS JOIN LATERAL jsonb_array_elements(g.item->'checks')
                 WITH ORDINALITY ref(obj,j)
             HAVING count(DISTINCT g.i)=jsonb_array_length(material->'targets')
               AND count(*)=count(DISTINCT obj->>'id')
               AND bool_and((
                  obj->>'id' ~ '^s[0-9a-f]{10}$'
                  AND obj->'evidence'=(claim->'supports'||(claim->'contradicts'))
                      ->(ref.j-1)::integer
                  AND obj->>'role'=CASE WHEN ref.j<=jsonb_array_length(
                      claim->'supports') THEN 'support' ELSE 'contrary' END
                  AND jsonb_typeof(material#>ARRAY[
                      'sources',obj->>'evidence','statement'])='string'
                  AND jsonb_array_length(g.item->'checks')=
                      jsonb_array_length(claim->'supports')
                      +jsonb_array_length(claim->'contradicts')
                ) IS TRUE))
        THEN RAISE EXCEPTION 'Different frozen citation checks'; END IF;
        DECLARE
            -- Freeze the SC161 strict schema independently of future SDK changes.
            fs_defs jsonb := '{
              "Grade":{"title":"Grade","type":"object","additionalProperties":false,
                "properties":{
                  "field":{"pattern":"^[a-z][a-z0-9_-]{0,79}$","title":"Field",
                           "type":"string"},
                  "meaning":{"enum":["kept","changed","missing","unsupported"],
                             "title":"Meaning","type":"string"},
                  "attribution":{"enum":["accurate","changed","missing"],
                                 "title":"Attribution","type":"string"},
                  "limits":{"enum":["intact","lost","overstated"],
                            "title":"Limits","type":"string"},
                  "figures":{"enum":["exact","changed","missing"],
                             "title":"Figures","type":"string"}},
                "required":["field","meaning","attribution","limits","figures"]},
              "Relation":{"enum":["observation","testimony","interpretation",
                "experience_contrast","scenario","action","market_rank","substitution",
                "audience_overlap","commercial_rivalry"],"type":"string"}}'::jsonb;
            fs_scores jsonb := '{
              "action":{"enum":["accept","unsupported","revise","omit","exclude",
                                "duplicate"],"title":"Action","type":"string"},
              "relation":{"$ref":"#/$defs/Relation"},
              "explanation":{"maxLength":1600,"minLength":1,
                             "title":"Explanation","type":"string"},
              "fields":{"items":{"$ref":"#/$defs/Grade"},"maxItems":7,
                        "minItems":1,"title":"Fields","type":"array"},
              "counterevidence":{"enum":["accounted","ignored","none"],
                                 "title":"Counterevidence","type":"string"},
              "shared_objection":{"title":"Shared Objection","type":"boolean"}
            }'::jsonb;
            fs_named boolean := step IN (12,14,16,19,21,23);
            fs_schema jsonb := fs_wire#>'{text,format,schema}';
            fs_n integer := jsonb_array_length(variants);
            fs_groups jsonb[] := ARRAY[]::jsonb[];
            fs_v record; fs_title text; fs_selected jsonb; fs_keys jsonb;
            fs_grades jsonb; fs_refs jsonb; fs_parts jsonb; fs_ids jsonb;
        BEGIN
            IF fs_named THEN
                fs_defs:=fs_defs #- '{Grade,properties,field}' #- '{Grade,required,0}';
            END IF;
            FOR fs_v IN
                SELECT g.item AS grp, c.claim, variants->(g.i-1)::integer AS branch
                FROM jsonb_array_elements(material->'segments')
                    WITH ORDINALITY g(item,i)
                JOIN jsonb_array_elements(material->'claims') c(claim)
                  ON claim#>'{link,unit_id}'=g.item->'unit_id'
                ORDER BY g.i
            LOOP
                fs_title:='Verdict';
                IF fs_named THEN
                    -- A recheck grades a nonempty ordered subset. Only independent
                    -- application replay can establish the actual changed fields.
                    fs_selected:=fs_schema->'$defs'
                        ->((fs_v.branch->>'title')||'_fields')->'required';
                    SELECT jsonb_agg(f.obj->'field' ORDER BY f.i),
                           jsonb_object_agg(f.obj->>'field',
                               '{"$ref":"#/$defs/Grade"}'::jsonb)
                    INTO fs_keys,fs_grades
                    FROM jsonb_array_elements(fs_v.claim->'fields')
                        WITH ORDINALITY f(obj,i)
                    WHERE step<19 OR fs_selected ? (f.obj->>'field');
                    IF fs_keys IS NULL OR fs_keys IS DISTINCT FROM fs_selected
                    THEN RAISE EXCEPTION 'Different frozen grading scope'; END IF;
                    IF array_position(fs_groups,fs_keys) IS NULL THEN
                        fs_groups:=array_append(fs_groups,fs_keys);
                    END IF;
                    fs_title:='Verdict'||(array_position(fs_groups,fs_keys)-1)::text;
                    fs_scores:=jsonb_set(fs_scores,'{fields}',jsonb_build_object(
                        'type','object','additionalProperties',false,
                        'required',fs_keys,'properties',fs_grades));
                END IF;
                SELECT jsonb_object_agg(s.k,jsonb_build_object(
                           '$ref','#/$defs/'||fs_title||'_'||s.k)),
                       jsonb_object_agg(fs_title||'_'||s.k,s.v)
                INTO fs_refs,fs_parts FROM jsonb_each(fs_scores) s(k,v);
                IF NOT (fs_defs ? (fs_title||'_fields')) THEN
                    fs_defs:=fs_defs||fs_parts;
                END IF;
                SELECT jsonb_agg(r.obj->'id' ORDER BY r.i) INTO fs_ids
                FROM jsonb_array_elements(fs_v.grp->'checks') WITH ORDINALITY r(obj,i);
                IF fs_v.branch IS DISTINCT FROM jsonb_build_object(
                    'title',fs_title,'type','object','additionalProperties',false,
                    'required','["unit_id","action","relation","explanation",
                    "checked","fields","counterevidence","shared_objection"]'::jsonb,
                    'properties',fs_refs||jsonb_build_object(
                        'unit_id',jsonb_build_object('type','string','title','Unit Id',
                            'pattern','^[a-z][a-z0-9_-]{0,79}$',
                            'enum',jsonb_build_array(fs_v.grp->'unit_id')),
                        'checked',jsonb_build_object('type','array',
                            'minItems',jsonb_array_length(fs_ids),
                            'maxItems',jsonb_array_length(fs_ids),
                            'items',jsonb_build_object('type','string','enum',fs_ids))))
                THEN RAISE EXCEPTION 'Different frozen verdict branch'; END IF;
            END LOOP;
            IF fs_schema IS DISTINCT FROM jsonb_build_object(
                '$defs',fs_defs,'title','SegmentJudgments','type','object',
                'additionalProperties',false,'required','["decisions"]'::jsonb,
                'properties',jsonb_build_object('decisions',jsonb_build_object(
                    'type','array','title','Decisions','minItems',fs_n,'maxItems',fs_n,
                    'items',CASE WHEN fs_n=1 THEN variants->0
                        ELSE jsonb_build_object('anyOf',variants) END)))
            THEN RAISE EXCEPTION 'Different frozen schema references'; END IF;
        END;
"""

# The original six language checks remain intact for every earlier
# contract. Explicit segment requests cannot enter that fallback, even
# through an unrelated study, a skipped slot or a blind-panel ticket.
_REVIEW = (
    """
    linked:=w.lane=2 AND EXISTS (
        SELECT FROM gmi.evaluation_tickets root
        JOIN gmi.evaluation_drafts d ON d.ticket=root.ticket AND d.frozen_retry
        WHERE root.study=w.study AND root.lane=1 AND root.stopped=d.approved);
    IF linked AND (pos IS DISTINCT FROM step OR step NOT BETWEEN 8 AND 23
        OR (step IN (8,12,14,16) AND request_hash IS NULL)
        OR NOT EXISTS (
            SELECT FROM gmi.evaluation_entries e
            WHERE e.ticket=task AND e.kind='inputs' AND e.position=7
              AND e.xmin<>pg_current_xact_id()::xid
              AND (step<>8 OR e.head=expected)))
    THEN RAISE EXCEPTION 'Invalid frozen review position'; END IF;
    IF request_hash IS NOT NULL AND convert_from(payload,'UTF8') IS JSON OBJECT THEN
        fs_wire:=convert_from(payload,'UTF8')::jsonb->'envelope';
    END IF;
    IF linked AND step IN (8,10,12,14,16,17,19,21,23)
        AND request_hash IS NOT NULL
    THEN
        SELECT convert_from(k.packet,'UTF8')::jsonb->'frozen' INTO STRICT transfer
        FROM gmi.evaluation_packets k
        JOIN gmi.evaluation_plans p ON p.study=k.study AND p.owner_id=who
            AND p.withdrawn IS NULL AND p.seal=encode(sha256(k.packet),'hex')
        WHERE k.study=w.study;
        IF (convert_from(payload,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS
            AND jsonb_typeof(fs_wire->'input')='string'
            AND (fs_wire->>'input') IS JSON OBJECT WITH UNIQUE KEYS
            AND fs_wire#>>'{metadata,gml_operation_id}'=op::text
            AND fs_wire#>>'{metadata,gml_stage}'='synthesis'
            AND fs_wire#>>'{metadata,gml_request_sha256}' ~ '^[0-9a-f]{64}$'
            AND encode(sha256(convert_to(fs_wire->>'instructions','UTF8')),'hex')
                =transfer->>'protocol'
            AND fs_wire#>>'{text,format,name}'='SegmentJudgments'
            AND fs_wire#>>'{text,format,type}'='json_schema'
            AND fs_wire#>'{text,format,strict}'='true'::jsonb
            AND fs_wire#>>'{text,format,schema,title}'='SegmentJudgments'
            AND fs_wire#>>'{text,format,schema,type}'='object'
            AND fs_wire#>'{text,format,schema,additionalProperties}'='false'::jsonb
            AND fs_wire#>'{text,format,schema,required}'='["decisions"]'::jsonb
        ) IS NOT TRUE THEN RAISE EXCEPTION 'Different segment protocol'; END IF;
        material:=(fs_wire->>'input')::jsonb;
        choices:=fs_wire#>'{text,format,schema,properties,decisions}';
        IF material->>'task' IS DISTINCT FROM (CASE step
                WHEN 8 THEN 'content_review' WHEN 10 THEN 'content_recheck'
                WHEN 17 THEN 'adjudication'
                ELSE CASE WHEN step<17 THEN 'final_review' ELSE 'language_recheck' END
            END)
           OR material->'language' IS DISTINCT FROM (CASE
                WHEN step IN (12,19) THEN '"en"'::jsonb
                WHEN step IN (14,21) THEN '"zh-CN"'::jsonb
                WHEN step IN (16,23) THEN '"zh-TW"'::jsonb ELSE 'null'::jsonb END)
           OR material ? 'checked_spans'
        THEN RAISE EXCEPTION 'Different segment review task'; END IF;
"""
    + _RETRY
    + _SEGMENTS
    + """
    ELSIF fs_wire#>>'{text,format,name}'='SegmentJudgments'
       OR fs_wire#>>'{text,format,schema,title}'='SegmentJudgments'
       OR encode(sha256(convert_to(fs_wire->>'instructions','UTF8')),'hex')
"""
)


def reserve(sql: str) -> str:
    """Fence the actual request before any hold, contact or provider call."""
    anchor = "needed text; tip text; tag text; fence uuid;"
    sql = replace_once(
        sql,
        anchor,
        anchor
        + """
    linked boolean; transfer jsonb; fs_wire jsonb;
    material jsonb; choices jsonb; variants jsonb;""",
    )
    return replace_once(
        sql,
        "IF w.lane>0 AND EXISTS (SELECT FROM gmi.evaluation_drafts d",
        _REVIEW
        + f"""            ='{SEGMENT_REVIEW}'
    THEN RAISE EXCEPTION 'Unlinked segment protocol';
    ELSIF w.lane>0 AND EXISTS (SELECT FROM gmi.evaluation_drafts d""",
    )
