"""Reuse exact preparation evidence; neutral taxonomy alone never qualifies."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.joint_contract import JointScope

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import changed_scope, inputs
    from test_joint_game_evidence import scope
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_target import changed_scope, inputs
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_strategy_core import NOW


def catalog_scope() -> JointScope:
    selected = scope(("igdb", "steam_store", "itad"), at=NOW)
    for stream, changes in (
        ("igdb", dict(game_type="unknown", evidence_references=("igdb:1950",))),
        (
            "steam_store",
            dict(
                game_type="unknown",
                evidence_references=("igdb:1950/steam:123456",),
            ),
        ),
        (
            "itad",
            dict(
                evidence_references=(
                    "steam:123456/itad:00000000-0000-4000-8000-000000000061",
                ),
            ),
        ),
    ):
        selected = changed_scope(selected, stream, **changes)
    return selected


@pytest.mark.parametrize("kind", ["unknown", "base_game", "remake", "remaster", "port"])
def test_saved_catalog_chain_qualifies_only_the_exact_steam_game(kind: str) -> None:
    selected = changed_scope(catalog_scope(), "igdb", game_type=kind)
    before = selected.model_dump_json()
    result = inputs(selected).bind()
    assert result.omission is None and result.collection is not None
    assert result.collection.request.steam_app_id == 123456
    assert result.collection.request.subject_id == "subject-0"
    assert selected.model_dump_json() == before
    assert selected.canonical_binding.game_type == kind
    assert selected.bindings[2].game_type == "unknown"


BAD_CHAINS: tuple[tuple[str, dict[str, Any]], ...] = (
    ("igdb", dict(evidence_references=("igdb:1951",))),
    ("steam_store", dict(evidence_references=("igdb:1950/steam:123457",))),
    ("steam_store", dict(method="author_confirmed_candidate")),
    ("itad", dict(game_type="unknown")),
    ("itad", dict(method="author_confirmed_candidate")),
    (
        "itad",
        dict(
            evidence_references=(
                "steam:123457/itad:00000000-0000-4000-8000-000000000061",
            )
        ),
    ),
    ("itad", dict(provider_id="00000000-0000-4000-8000-000000000062")),
    ("itad", dict(evidence_references=("title:Clockwork-Orchard",))),
)


@pytest.mark.parametrize(("stream", "changes"), BAD_CHAINS)
def test_incomplete_or_conflicting_chain_cannot_upgrade_unknown(
    stream: str, changes: dict[str, Any]
) -> None:
    result = inputs(changed_scope(catalog_scope(), stream, **changes)).bind()
    assert result.collection is None and result.omission == "non_game_identity"


@pytest.mark.parametrize("missing", ["requested", "binding"])
def test_missing_catalog_is_a_zero_call_source_omission(missing: str) -> None:
    data = catalog_scope().model_dump()
    if missing == "requested":
        data["requested_streams"] = ("igdb", "steam_store")
        data["use_versions"] = tuple(
            row for row in data["use_versions"] if row["stream"] != "itad"
        )
    else:
        data["bindings"] = tuple(
            row for row in data["bindings"] if row["stream"] != "itad"
        )
        data["binding_exclusions"] = (dict(stream="itad", reason="timeout"),)
    result = inputs(JointScope.model_validate(data)).bind()
    assert result.collection is None and result.omission == "non_game_identity"


@pytest.mark.parametrize(
    "kind", ["dlc", "expansion", "episode", "expanded_game", "standalone_expansion"]
)
def test_catalog_game_does_not_override_selected_addon_or_related_product(
    kind: str,
) -> None:
    result = inputs(changed_scope(catalog_scope(), "igdb", game_type=kind)).bind()
    assert result.collection is None and result.omission == "non_game_identity"
