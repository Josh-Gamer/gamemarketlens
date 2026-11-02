"""Fixed country-projection checks embedded in the commercial journal command."""

# Reviewed SQL literals; no function, role or direct table grant is added.
# ruff: noqa: E501

VALIDATE_COUNTRIES = """
        IF payload->>'version'='gamalytic-detail-snapshot-v2' THEN
            geo:=payload->'countries';
            IF jsonb_typeof(geo) IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Gamalytic country projection unavailable.'; END IF;
            SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(geo) key;
            IF keys IS DISTINCT FROM ARRAY['basis','code_standard','field','list_extent','measurement_period',
                    'omissions','population','reason','returned_count','rows','sample_denominator','state','unit','version']
               OR geo->>'version' IS DISTINCT FROM 'gamalytic-countries-v1'
               OR geo->>'field' IS DISTINCT FROM 'countryData'
               OR geo->>'unit' IS DISTINCT FROM 'percent'
               OR geo->>'basis' IS DISTINCT FROM 'supplier_estimate'
               OR geo->>'population' IS DISTINCT FROM 'supplier_player_estimate'
               OR geo->>'code_standard' IS DISTINCT FROM 'supplier_declared_iso3166_alpha2'
               OR geo->>'list_extent' IS DISTINCT FROM 'bounded_supplier_list'
               OR geo->>'sample_denominator' IS DISTINCT FROM 'not_supplied'
               OR geo->>'measurement_period' IS DISTINCT FROM 'not_supplied'
               OR COALESCE(geo->>'state','') NOT IN('available','partial','unavailable')
               OR jsonb_typeof(geo->'rows') IS DISTINCT FROM 'array'
               OR jsonb_typeof(geo->'omissions') IS DISTINCT FROM 'array'
               OR jsonb_typeof(geo->'returned_count') NOT IN('null','number')
               OR (geo->'returned_count'<>'null'::jsonb AND geo->>'returned_count' !~ '^([0-9]|10)$')
            THEN RAISE EXCEPTION 'Gamalytic country meaning or shape differs.'; END IF;
            country_count:=jsonb_array_length(geo->'rows');
            geo_omitted:=jsonb_array_length(geo->'omissions');
            IF country_count>10 OR geo_omitted>10
            THEN RAISE EXCEPTION 'Gamalytic country inventory exceeds bound.'; END IF;
            FOR entry IN SELECT jsonb_array_elements(geo->'rows') LOOP
                IF jsonb_typeof(entry) IS DISTINCT FROM 'object'
                THEN RAISE EXCEPTION 'Gamalytic country row differs.'; END IF;
                SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(entry) key;
                IF keys IS DISTINCT FROM ARRAY['percentage','source_code','source_index']
                   OR jsonb_typeof(entry->'source_code') IS DISTINCT FROM 'string'
                   OR entry->>'source_code' !~ '^[a-zA-Z]{2}$'
                   OR jsonb_typeof(entry->'source_index') IS DISTINCT FROM 'number'
                   OR entry->>'source_index' !~ '^[0-9]$'
                   OR jsonb_typeof(entry->'percentage') IS DISTINCT FROM 'string'
                   OR char_length(entry->>'percentage') NOT BETWEEN 1 AND 40
                   OR entry->>'percentage' !~ '^-?[0-9]+([.][0-9]+)?([eE][+-]?[0-9]+)?$'
                THEN RAISE EXCEPTION 'Gamalytic country value differs.'; END IF;
                measure:=(entry->>'percentage')::numeric;
                IF measure<0 OR measure>100 OR scale(trim_scale(measure))>18
                THEN RAISE EXCEPTION 'Gamalytic country precision differs.'; END IF;
                geo_total:=geo_total+measure;
                geo_codes:=array_append(geo_codes,lower(entry->>'source_code'));
                geo_indices:=array_append(geo_indices,(entry->>'source_index')::integer);
            END LOOP;
            FOR entry IN SELECT jsonb_array_elements(geo->'omissions') LOOP
                IF jsonb_typeof(entry) IS DISTINCT FROM 'object'
                THEN RAISE EXCEPTION 'Gamalytic country omission differs.'; END IF;
                SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(entry) key;
                IF keys IS DISTINCT FROM ARRAY['reason','source_index']
                   OR COALESCE(entry->>'reason','') NOT IN('invalid_code','invalid_percentage')
                   OR jsonb_typeof(entry->'source_index') IS DISTINCT FROM 'number'
                   OR entry->>'source_index' !~ '^[0-9]$'
                THEN RAISE EXCEPTION 'Gamalytic country omission value differs.'; END IF;
                geo_indices:=array_append(geo_indices,(entry->>'source_index')::integer);
            END LOOP;
            IF geo_total>100 OR EXISTS(SELECT 1 FROM unnest(geo_codes) code GROUP BY code HAVING count(*)>1)
               OR (cardinality(geo_indices)>0 AND (
                    geo->'returned_count'='null'::jsonb
                    OR (SELECT array_agg(i ORDER BY i) FROM unnest(geo_indices) i)
                       IS DISTINCT FROM ARRAY(SELECT generate_series(0,(geo->>'returned_count')::integer-1))))
            THEN RAISE EXCEPTION 'Gamalytic country coverage differs.'; END IF;
            IF geo->>'state'='unavailable' THEN
                IF country_count<>0 OR COALESCE(geo->>'reason','') NOT IN(
                        'not_returned','null','empty','invalid_shape','too_many_countries',
                        'duplicate_country','inconsistent_total','no_valid_countries')
                   OR (geo->>'reason'='no_valid_countries' AND (
                        geo_omitted=0 OR (geo->>'returned_count')::integer IS DISTINCT FROM geo_omitted))
                   OR (geo->>'reason'<>'no_valid_countries' AND geo_omitted<>0)
                   OR (geo->>'reason' IN('not_returned','null','invalid_shape','too_many_countries')
                        AND geo->'returned_count' IS DISTINCT FROM 'null'::jsonb)
                   OR (geo->>'reason'='empty' AND geo->'returned_count' IS DISTINCT FROM '0'::jsonb)
                   OR (geo->>'reason' IN('duplicate_country','inconsistent_total','no_valid_countries')
                        AND COALESCE((geo->>'returned_count')::integer,0)=0)
                THEN RAISE EXCEPTION 'Gamalytic unavailable countries differ.'; END IF;
            ELSIF country_count=0 OR geo->'reason' IS DISTINCT FROM 'null'::jsonb
               OR (geo->>'returned_count')::integer IS DISTINCT FROM country_count+geo_omitted
               OR (geo->>'state'='partial') IS DISTINCT FROM (geo_omitted>0)
            THEN RAISE EXCEPTION 'Gamalytic available countries differ.'; END IF;
        END IF;
"""
