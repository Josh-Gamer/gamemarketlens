from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime

from game_market_intel.research_reports.source_projection import (
    resolve_structured_locator,
)
from game_market_intel.research_reports.wikidata_fact_projector import (
    WIKIDATA_SELECTOR_PRIVATE_OWNER_KEYS,
    WikidataStructuredFactProjector,
)
from game_market_intel.services.selected_wikidata_research_report import (
    build_wikidata_validated_material,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_PROJECTION_SCHEMA,
    ProjectedWikidataGameProfile,
    WikidataGameProfileProjectionV1,
    WikidataItemValue,
    project_wikidata_game_profile,
)

_NOW = datetime(2026, 8, 11, tzinfo=UTC)


def _statement(property_id: str, qid: str) -> dict[str, object]:
    return {
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": property_id,
            "datatype": "wikibase-item",
            "datavalue": {
                "type": "wikibase-entityid",
                "value": {
                    "entity-type": "item",
                    "numeric-id": int(qid[1:]),
                    "id": qid,
                },
            },
        },
    }


def _profile() -> ProjectedWikidataGameProfile:
    primary = project_wikidata_game_profile(
        {
            "entities": {
                "Q42": {
                    "type": "item",
                    "id": "Q42",
                    "labels": {"en": {"language": "en", "value": "Synthetic Quest"}},
                    "claims": {
                        "P178": [
                            _statement("P178", "Q100"),
                            _statement("P178", "Q100"),
                            _statement("P178", "Q101"),
                        ],
                        "P400": [_statement("P400", "Q200")],
                        "P136": [_statement("P136", "Q300")],
                        "P404": [_statement("P404", "Q400")],
                    },
                }
            }
        },
        "Q42",
        "en",
        retrieved_at=_NOW,
    )
    projection = replace(
        primary.structured_projection,
        developers=(
            WikidataItemValue(
                "Q100",
                "https://www.wikidata.org/wiki/Q100",
                "Synthetic Studio",
                "en",
            ),
            WikidataItemValue(
                "Q100",
                "https://www.wikidata.org/wiki/Q100",
                "Synthetic Studio",
                "en",
            ),
            WikidataItemValue("Q101", "https://www.wikidata.org/wiki/Q101"),
        ),
        platforms=(
            WikidataItemValue(
                "Q200",
                "https://www.wikidata.org/wiki/Q200",
                "Synthetic Platform",
                "en",
            ),
        ),
        genres=(WikidataItemValue("Q300", "https://www.wikidata.org/wiki/Q300"),),
        game_modes=(
            WikidataItemValue(
                "Q400",
                "https://www.wikidata.org/wiki/Q400",
                "Single-player",
                "en",
            ),
        ),
    )
    content_text = json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return replace(
        primary,
        content_text=content_text,
        structured_projection=projection,
    )


def _with_projection(
    profile: ProjectedWikidataGameProfile,
    projection: WikidataGameProfileProjectionV1,
) -> ProjectedWikidataGameProfile:
    content_text = json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return replace(
        profile,
        content_text=content_text,
        structured_projection=projection,
    )


def test_wikidata_item_facts_render_labels_with_qids_and_conditional_limits() -> None:
    _research_object, material = build_wikidata_validated_material(
        _profile(),
        revision=3,
    )

    owned = WikidataStructuredFactProjector().project(material)
    by_owner = {draft.owner_key: draft.draft for draft in owned}

    organizations = by_owner["wikidata.organizations"]
    assert organizations.statement.count('"Synthetic Studio" (Q100)') == 2
    assert "Wikidata references item Q101" in organizations.statement
    assert organizations.limitation == (
        "1 linked item value(s) remain unresolved; exact QIDs and entity URLs "
        "are retained in evidence."
    )
    assert by_owner["wikidata.platforms"].statement.endswith(
        'Wikidata references item "Synthetic Platform" (Q200).'
    )
    assert by_owner["wikidata.platforms"].limitation is None
    assert by_owner["wikidata.game_modes"].classification == "observation"
    assert all(draft.draft.classification != "analysis_inference" for draft in owned)


def test_wikidata_item_locator_retains_qid_url_label_and_actual_language() -> None:
    _research_object, material = build_wikidata_validated_material(
        _profile(),
        revision=3,
    )

    resolved = resolve_structured_locator(
        f"json:{WIKIDATA_PROJECTION_SCHEMA}#/developers/0",
        material.structured_projection,
    )

    assert resolved == {
        "entity_url": "https://www.wikidata.org/wiki/Q100",
        "label": "Synthetic Studio",
        "label_language": "en",
        "qid": "Q100",
    }


def test_wikidata_source_scope_and_selector_private_owners_are_exact() -> None:
    _research_object, material = build_wikidata_validated_material(
        _profile(),
        revision=3,
    )
    owned = WikidataStructuredFactProjector().project(material)
    by_owner = {draft.owner_key: draft.draft for draft in owned}

    scope = by_owner["wikidata.source_scope_limitation"].statement
    assert "at most one same-source linked-item label batch" in scope
    assert "no second provider source" in scope
    assert "SPARQL" in scope and "recursive expansion" in scope
    assert "linked claims, descriptions, or aliases" in scope
    projection_limit = by_owner["wikidata.projection_limitation"].statement
    assert "best-rank statements" in projection_limit
    assert "preserves exact QIDs" in projection_limit
    assert "qualifiers or references" in projection_limit
    assert "label-stage limitations" in projection_limit
    assert WIKIDATA_SELECTOR_PRIVATE_OWNER_KEYS == frozenset(
        {
            "wikidata.instance",
            "wikidata.organizations",
            "wikidata.platforms",
            "wikidata.taxonomy_series",
            "wikidata.game_modes",
            "wikidata.projection_limitation",
        }
    )


def test_wikidata_label_stage_limitation_is_visible_and_count_only() -> None:
    profile = _profile()
    projection = replace(
        profile.structured_projection,
        projection_limitations=(
            {
                "code": "linked_item_labels_unavailable",
                "detail": "Linked-item labels were unavailable for 4 requested QIDs.",
            },
        ),
    )
    _research_object, material = build_wikidata_validated_material(
        _with_projection(profile, projection),
        revision=3,
    )

    owned = WikidataStructuredFactProjector().project(material)
    by_owner = {draft.owner_key: draft.draft for draft in owned}

    assert by_owner["wikidata.projection_limitation"].statement.endswith(
        "Label-stage limitations: Linked-item labels were unavailable for 4 "
        "requested QIDs."
    )


def test_wikidata_source_digest_covers_exact_canonical_labels_deterministically() -> (
    None
):
    profile = _profile()
    _research_object, material = build_wikidata_validated_material(profile, revision=3)
    _same_object, same_material = build_wikidata_validated_material(
        profile,
        revision=3,
    )
    changed_projection = replace(
        profile.structured_projection,
        developers=tuple(
            replace(value, label="Changed Studio") if value.qid == "Q100" else value
            for value in profile.structured_projection.developers
        ),
    )
    changed_profile = _with_projection(profile, changed_projection)
    _changed_object, changed_material = build_wikidata_validated_material(
        changed_profile,
        revision=3,
    )

    assert material.material.source_record.content_sha256 == (
        same_material.material.source_record.content_sha256
    )
    assert material.material.source_record.content_sha256 != (
        changed_material.material.source_record.content_sha256
    )
    assert material.material.content_text == profile.content_text
    assert material.material.source_record.safe_excerpt == profile.content_text[:500]
    assert not hasattr(profile, "raw_response")
