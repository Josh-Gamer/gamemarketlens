"""The name readback uses only ordered IDs from the actual aggregate."""

from __future__ import annotations

import json
import pickle
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest
from pydantic import TypeAdapter

from game_market_intel.api.bff_lookup_exchange import name_pin, result_pin
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_search_admission import search_draw
from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_delivery import challenge_pin
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.identity.game_matches import (
    _successful_attempt,
    _timeout_attempt,
    aggregate_game_identity_matches,
)
from game_market_intel.identity.models import IdentityCandidate, NameIdentityRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.standing_tasks import Task, verify_profile_selection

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


def test_explicit_selection_uses_full_ordered_client_receipt() -> None:
    # Same ordered wire vector as standingDelivery.test.ts, before ranking.
    first, second = (
        fixtures._igdb_candidate(n, f"Game {n}").model_copy(
            update={"candidate_id": f"idc-{n:012d}"}
        )
        for n in (101, 102)
    )
    result = NameResult(_response(first, second))
    wire = (
        f'["gml-client-name-v1","{_OPERATION}",'
        '[[101,"idc-000000000101"],[102,"idc-000000000102"]]]'
    )
    received = sha256(wire.encode()).hexdigest()
    assert result.client_receipt(_OPERATION) == received
    owner = sha256(
        f'["standing-client-receipt-v1","{_OPERATION}","{received}"]'.encode()
    ).hexdigest()
    for row in (second, first):
        result.verify_selection(
            _OPERATION, owner, game=int(row.source_game_id), candidate=row.candidate_id
        )
    for rows in ((second, first), (second,), ()):
        with pytest.raises(ValueError, match="^Unverified name selection"):
            NameResult(_response(*rows)).verify_selection(
                _OPERATION, owner, game=102, candidate=second.candidate_id
            )
    for challenge, proof, game, candidate in (
        (_INTENT, owner, 102, second.candidate_id),
        (_OPERATION, received, 102, second.candidate_id),
        (_OPERATION, owner, 101, second.candidate_id),
        (_OPERATION, owner, 102, first.candidate_id),
    ):
        with pytest.raises(ValueError, match="^Unverified name selection"):
            result.verify_selection(challenge, proof, game=game, candidate=candidate)


def test_profile_requires_the_confirmed_list_and_a_separate_eligible_target() -> None:
    from test_standing_enrolment import _candidate
    from test_standing_intake import debit

    b = _candidate(post_cutoff=True).binding
    assert b.intake is not None
    w = b.window
    row = debit(b.cycle, 1, True, "name")
    first, second = _rows()
    result = NameResult(_response(first, second))
    parent = uuid4()
    child = search_draw(parent)
    intent = name_pin(
        NameIdentityRequest(mode="name", game_name="Synthetic Lantern", language="en")
    )
    proof = result.proof(digest(["provider-draw-v1", w.pin, str(child)]), intent)
    pin = challenge_pin(w.permission, 1, parent, row.observation, proof, None, None)
    owner = digest(["standing-client-receipt-v1", pin, result.client_receipt(pin)])
    step = timedelta(seconds=1)
    at = w.starts + 30 * step
    name = Task(
        parent=parent,
        login=digest("fixture session"),
        intent=intent,
        lane="name",
        ordinal=1,
        submitted=at,
        deadline=at + 300 * step,
        scope=w.permission,
        approval=b.intake[0],
        supplement=b.intake[1],
        observation=row.observation,
        received=at + 3 * step,
        receipt=proof,
    )
    receipt = AuditReceipt(
        lane="name",
        ordinal=1,
        observation=row.observation,
        request=child,
        proof=proof,
        phases=15,
        calls=4 + (row.wikidata_permits or 0),
        reserved=row.bytes,
        received=948,
        charged_http=row.http,
        charged_bytes=row.bytes,
        closed=at + 2 * step,
        stopped=False,
        withdrawn=False,
        client_receipt=owner,
    )
    choice = ProfileRequest(
        action="review_profile",
        igdb_id=second.source_game_id,
        selected_title=second.canonical_title,
    )
    eligible = ProfileRequest(
        action="review_profile", igdb_id=9, selected_title="Synthetic Lantern"
    )
    use = TrialSourceUse(
        stream="igdb",
        version="synthetic-v1",
        storage=False,
        model_text=False,
        model_metrics=False,
        display=True,
        export=False,
    )

    def rights(grant: TrialSourceUse) -> str:
        return digest(
            [
                "selected-profile-v1",
                choice.model_dump(mode="json"),
                grant.model_dump(mode="json"),
            ]
        )

    task = Task(
        parent=uuid4(),
        login=name.login,
        intent=rights(use),
        lane="profile",
        ordinal=2,
        submitted=at + 5 * step,
        deadline=at + 305 * step,
        scope=name.scope,
        approval=name.approval,
        supplement=name.supplement,
        observation=None,
        received=None,
        receipt=None,
    )

    def check(
        prior: Task = name,
        following: Task = task,
        audit: AuditReceipt = receipt,
        matches: NameResult = result,
        *,
        candidate: str = second.candidate_id,
        when: datetime = at + 3 * step,
        qualified: ProfileRequest = eligible,
        grant: TrialSourceUse = use,
    ) -> None:
        verify_profile_selection(
            b,
            prior,
            following,
            audit,
            matches,
            choice=choice,
            candidate=candidate,
            chosen_at=when,
            eligible=qualified,
            use=grant,
        )

    check()
    # Rehydrate task evidence. The transient list must be supplied separately.
    frame = TypeAdapter(tuple[Task, Task, AuditReceipt])
    restored = frame.validate_json(frame.dump_json((name, task, receipt)))
    check(*restored, matches=NameResult(_response(*_rows())))
    with pytest.raises(Unsettled):
        check(*restored, matches=NameResult(_response(second, first)))
    with pytest.raises(Unsettled):
        check(candidate=first.candidate_id)
    with pytest.raises(Unsettled):
        check(qualified=eligible.model_copy(update={"igdb_id": first.source_game_id}))
    with pytest.raises(Unsettled):
        check(qualified=eligible.model_copy(update={"selected_title": "Other"}))
    for when in (at + 2 * step, task.submitted):
        with pytest.raises(Unsettled):
            check(when=when)
    for field, value in (
        ("ordinal", 1),
        ("parent", parent),
        ("scope", _INTENT),
        ("approval", _INTENT),
        ("login", _INTENT),
        ("intent", _INTENT),
    ):
        with pytest.raises(Unsettled):
            check(following=task.model_copy(update={field: value}))
    for invalid in (
        replace(receipt, client_receipt=proof),
        replace(receipt, request=uuid4()),
        replace(receipt, phases=14),
        replace(receipt, stopped=True),
        replace(receipt, withdrawn=True),
    ):
        with pytest.raises(Unsettled):
            check(audit=invalid)
    with pytest.raises(Unsettled):
        check(grant=use.model_copy(update={"version": "synthetic-v2"}))
    # Even a matching intent must not turn the wrong grant into permission.
    for denied in (
        use.model_copy(update={"display": False}),
        use.model_copy(update={"stream": "wikidata"}),
    ):
        rebound = task.model_copy(update={"intent": rights(denied)})
        with pytest.raises(Unsettled):
            check(following=rebound, grant=denied)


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
