"""SC150 admission. Synthetic sealed settlements and interrupted lookup only."""

from dataclasses import replace
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
from test_experiment_sealed_carry import Study, sealed_case, sealed_ready

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.research_reports.quality_pair.experiment_recovery import Contacts
from game_market_intel.services.experiment_native_capacity import Lane, inventory
from game_market_intel.services.experiment_prefix_decision import interrupted_inventory
from game_market_intel.services.experiment_reference_rights import Citation
from tools.experiment_reference_basis import Opening


@pytest.fixture(scope="module")
def study() -> Study:
    return sealed_case()


def _retry(permits: tuple[UUID, ...]) -> LookupRetry:
    return LookupRetry(
        prior_seal=digest("withdrawn prior attempt"),
        ticket=uuid4(),
        sample=uuid4(),
        permit=permits[-1],
        authority=digest("independent decision"),
        history=inventory(frozenset(permits)),
    )


def _sources(permits: tuple[UUID, ...]) -> Mock:
    spent = len(permits)
    lane = Lane(
        plan=digest("second plan"),
        completed=None,
        mapping=None,
        references=1,
        prior=Contacts(groups=0, business=spent, verification=0, total=spent),
        issued=spent,
        inventory_key=inventory(frozenset(permits)),
        normal_ceiling=spent + 14,
        original_cutoff=None,
    )
    first = Mock(path=route(completed=True, mapped=False, references=1))
    source = Mock()
    source.order.lanes = (first, lane)
    source.order.key = digest("source allocation")
    source.live = (Mock(), Mock(permits=frozenset(permits)))
    return source


def test_draft_keeps_all_settlements_and_an_independent_decision(study: Study) -> None:
    event, view, proof, suffix = study
    uses, current = sealed_ready(study)
    old = suffix.target
    link = old.continuation
    assert link and link.sealed
    assert b"lookup_retry" not in old.pack()
    assert Registration.model_validate_json(old.pack()).seal == proof.destination
    permits = tuple(uuid4() for _ in range(14))
    retry = _retry(permits)
    sources = _sources(permits)
    citation = Citation(
        old.order.owner,
        old.trial,
        Mock(key=current.prefix.rights),
        Mock(key=digest("old terms")),
        Mock(key=digest("new terms")),
        digest("holder"),
        uses,
    )
    opening = Opening(
        event,
        view,
        current.prefix,
        current.projections,
        sources,
        citation,
        current.protocol,
        current.common,
        current.directory,
    )
    packet = old.model_copy(
        update={"continuation": None, "version": "paired-registration-v1"}
    )
    renewed, cited = opening.draft(
        packet,
        acquisition_seconds=180,
        settled=link.draft,
        review=link.review,
        recovery=link.recovery,
        recheck=link.recheck,
        sealed=link.sealed,
        lookup_retry=retry,
    )
    sources.preflight.assert_called_once_with(
        renewed, event.batch, current.prefix, view
    )
    assert renewed.seal != proof.destination and cited.decisions.carry != proof.key
    assert renewed.budget == proof.budget
    grant = Registration.model_validate_json(renewed.pack()).continuation
    assert grant and grant.lookup_retry == retry and grant.sealed == link.sealed
    assert grant.execution_positions == link.execution_positions
    assert len(grant.execution_positions) == 23
    assert grant.until == link.until
    ticket = Ticket(
        ticket=uuid4(),
        binding=digest("new binding"),
        lane=2,
        opens=uses.opens,
        deadline=uses.closes,
        stopped=None,
    )
    assert not ticket.execution_references(renewed)
    for key in retry.identities:
        repeated = ticket.model_copy(update={"ticket": key})
        with pytest.raises(ValueError, match="lookup"):
            repeated.execution_references(renewed)
        with pytest.raises(PermissionError, match="second sample"):
            opening.observe(
                replace(suffix, target=renewed),
                request=uuid4(),
                approved=cited.decisions.key,
                binding=link.sealed.binding(renewed.seal),
                basis=digest("basis"),
                operation=uuid5(key, "control-v1/1"),
                day_used=0,
                ordinary=0,
                following=key,
            )


def test_retry_is_only_for_the_exact_interrupted_pair(study: Study) -> None:
    old = study[3].target
    link = old.continuation
    assert link and link.sealed
    retry = _retry(tuple(uuid4() for _ in range(14)))
    for fault in (
        {"ticket": UUID(int=0)},
        {"sample": retry.permit},
        {"ticket": link.ticket},
        {"sample": old.targets[1].sample},
        {"permit": link.sealed.operations[-1]},
        {"authority": retry.history},
        {"history": "0" * 64},
        {"prior_seal": link.sealed.seal},
    ):
        edited = retry.model_copy(update=fault)
        changed = link.model_copy(update={"lookup_retry": edited})
        with pytest.raises(ValueError):
            old.model_copy(update={"continuation": changed}).pack()
    mapped = route(completed=False, mapped=True, references=1)
    for delta in (
        {"sealed": None},
        {"acquisition_seconds": None},
        {"paths": (link.paths[0], mapped)},
    ):
        changed = link.model_copy(update={"lookup_retry": retry, **delta})
        with pytest.raises(ValueError, match="lookup continuation"):
            old.model_copy(update={"continuation": changed}).pack()


def test_count_unresolved_permit_once_and_keep_old_allowance_separate() -> None:
    permits = tuple(uuid4() for _ in range(14))
    old, current = _sources(permits[:8]), _sources(permits)
    retry = _retry(permits)
    assert interrupted_inventory(old, None) == inventory(frozenset(permits[:8]))
    assert interrupted_inventory(current, retry) == retry.history
    with pytest.raises(PermissionError):
        interrupted_inventory(old, retry)
    with pytest.raises(PermissionError):
        interrupted_inventory(current, None)
    for bad in (
        {"history": inventory(frozenset(permits[:8]))},
        {"permit": uuid4()},
        {"ticket": permits[0]},
        {"sample": permits[1]},
    ):
        with pytest.raises(PermissionError):
            interrupted_inventory(current, retry.model_copy(update=bad))
    current.live[1].permits = frozenset((*permits[:-2], uuid4(), retry.permit))
    with pytest.raises(PermissionError):
        interrupted_inventory(current, retry)


def test_no_inflation_or_shorter_approved_route() -> None:
    permits = tuple(uuid4() for _ in range(14))
    retry = _retry(permits)
    current = _sources(permits)
    first, lane = current.order.lanes
    for change in (
        {"normal_ceiling": 29},
        {"normal_ceiling": 27},
        {"prior": _sources(permits[:8]).order.lanes[1].prior},
        {"issued": 13},
        {"mapping": digest("omit lookup")},
        {"references": 2},
        {"inventory_key": digest("wrong")},
    ):
        current.order.lanes = (first, lane.model_copy(update=change))
        with pytest.raises(PermissionError):
            interrupted_inventory(current, retry)
