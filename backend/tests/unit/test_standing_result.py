"""The name readback uses only ordered IDs from the actual aggregate."""

from __future__ import annotations

import json
import pickle
from dataclasses import FrozenInstanceError
from hashlib import sha256
from typing import TYPE_CHECKING, cast

import pytest

from game_market_intel.api.bff_lookup_exchange import result_pin
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.identity.game_matches import (
    _successful_attempt,
    _timeout_attempt,
    aggregate_game_identity_matches,
)
from game_market_intel.identity.models import IdentityCandidate

if TYPE_CHECKING:
    import test_game_identity_matches as fixtures
else:
    from tests.unit import test_game_identity_matches as fixtures

_OPERATION = "a" * 64
_INTENT = "b" * 64


def _rows() -> tuple[IdentityCandidate, ...]:
    return (
        fixtures._igdb_candidate(103, "Private game"),
        fixtures._igdb_candidate(9, "Synthetic Lantern"),
    )


def _response(
    *rows: IdentityCandidate, wiki_timeout: bool = False
) -> GameIdentityMatchResolveData:
    wiki = fixtures._wikidata_candidate("Q17", "Private label", "video game")
    return aggregate_game_identity_matches(
        fixtures._request(),
        wikidata_attempt=(
            _timeout_attempt("wikidata")
            if wiki_timeout
            else _successful_attempt("wikidata", fixtures._wikidata_result(wiki))
        ),
        igdb_attempt=_successful_attempt("igdb", fixtures._igdb_result(*rows)),
    )


@pytest.mark.parametrize("count", [0, 1, 2, 5])
@pytest.mark.parametrize("wiki_timeout", [True, False])
def test_original_order_and_v1_bytes(count: int, wiki_timeout: bool) -> None:
    candidates = (
        *_rows(),
        *(fixtures._igdb_candidate(n, f"Game {n}") for n in (8, 7, 6)),
    )[:count]
    data = _response(*candidates, wiki_timeout=wiki_timeout)
    result = NameResult.from_matches(data)
    wire = json.dumps(
        [
            "igdb-name-result-v1",
            _OPERATION,
            _INTENT,
            [[row.source_game_id, row.candidate_id] for row in candidates],
        ],
        separators=(",", ":"),
    )
    proof = result.proof(_OPERATION, _INTENT)
    assert proof == sha256(wire.encode()).hexdigest()
    assert proof == result_pin(_OPERATION, _INTENT, candidates)
    assert result.proof(_INTENT, _OPERATION) != proof
    if count > 1:
        assert result_pin(_OPERATION, _INTENT, candidates[::-1]) != proof


def test_name_projection_is_detached_immutable_and_not_serializable() -> None:
    data = _response(*_rows())
    result = NameResult(data)
    wiki, first, _ = data.provider_records
    before = result.proof(_OPERATION, _INTENT)
    assert result._pairs == ((103, "idc-000000000067"), (9, "idc-000000000009"))
    assert all(
        private not in repr(result)
        for private in (
            data.requested_name,
            wiki.display_title,
            first.display_title,
            first.source_candidate_id,
        )
    )
    object.__setattr__(first, "provider_record_id", 42)
    assert result.proof(_OPERATION, _INTENT) == before
    with pytest.raises(FrozenInstanceError):
        setattr(result, "_pairs", ())
    with pytest.raises(TypeError):
        pickle.dumps(result)


@pytest.mark.parametrize(
    "change",
    [
        {"provider_record_id": True},
        {"provider_record_id": "103"},
        {"provider_record_id": 0},
        {"provider_record_id": 9},
        {"source_candidate_id": "idc-000000000009"},
        {"source_candidate_id": "wdc-000000000011"},
        {"source_candidate_id": "Private invalid value"},
        {"provider_order": 1},
        {"provider_order": True},
        {"provider": "wikidata"},
    ],
)
def test_bad_igdb_row_rejected_without_contents(change: dict[str, object]) -> None:
    data = _response(*_rows())
    wiki, first, last = data.provider_records
    bad = first.model_copy(update=change)
    changed = data.model_copy(update={"provider_records": (wiki, bad, last)})
    with pytest.raises(ValueError, match="^Unverified name result[.]$") as failure:
        NameResult.from_matches(changed)
    assert failure.value.__context__ is None


@pytest.mark.parametrize(
    "change",
    [
        {"record_count": True},
        {"record_count": 1},
        {"record_count": 0, "status": "empty"},
        {"provider": "wikidata"},
        {"error_category": "identity_timeout"},
    ],
)
def test_status_and_count_must_match(change: dict[str, object]) -> None:
    data = _response(*_rows())
    wiki, igdb = data.provider_statuses
    statuses = (wiki, igdb.model_copy(update=change))
    with pytest.raises(ValueError):
        NameResult(data.model_copy(update={"provider_statuses": statuses}))


@pytest.mark.parametrize("status", ["unavailable", "failed", "canceled"])
def test_only_explicit_empty_can_prove_no_results(status: str) -> None:
    data = _response()
    wiki, _ = data.provider_statuses
    failed = _timeout_attempt("igdb")
    invalid = wiki.model_copy(
        update={
            "provider": "igdb",
            "status": status,
            "error_category": failed.error_category,
            "record_count": 0,
        }
    )
    with pytest.raises(ValueError):
        NameResult(data.model_copy(update={"provider_statuses": (wiki, invalid)}))


def test_mixed_reordered_or_wrong_response_rejected() -> None:
    data = _response(*_rows())
    wiki, first, last = data.provider_records
    for records in ((first, wiki, last), (wiki, last, first), (wiki, wiki, last)):
        with pytest.raises(ValueError):
            NameResult(data.model_copy(update={"provider_records": records}))
    with pytest.raises(ValueError):
        NameResult(cast(GameIdentityMatchResolveData, data.model_dump()))


@pytest.mark.parametrize("bad", ["0" * 64, "A" * 64, "a" * 63, "a" * 64 + "\n"])
def test_invalid_result_bindings(bad: str) -> None:
    result = NameResult.from_matches(_response())
    with pytest.raises(ValueError):
        result.proof(_OPERATION, bad)
    with pytest.raises(ValueError):
        result.proof(bad, _INTENT)
