"""SC176 control handoff with synthetic SC175 history and no live connections."""

import asyncio
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import cast
from unittest.mock import Mock
from uuid import UUID

import pytest
import test_review_preparation_coordinator as prior
from alembic.config import Config
from test_database_plan import TARGET, Transition, hosted
from test_standing_upgrade import _connection, _Writer

from alembic import command
from game_market_intel.storage.postgresql import observation_validity_catalog as catalog
from game_market_intel.storage.postgresql import observation_validity_upgrade as upgrade
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_hosting import Verified
from tools.database_migration import (
    OBSERVATION_VALIDITY,
    REVIEW_PREPARATION,
    Catalog,
    Coordinator,
    Observation,
    ObservationValidityObservation,
    ObservationValidityUpgrade,
    ObservationValidityWrite,
    ReviewPreparationObservation,
    ReviewPreparationUpgrade,
    ReviewPreparationWrite,
    adapter_pin,
)
from tools.database_plan import digest
from tools.database_reconciliation import Reconciliation

_AFTER = Catalog(
    catalog.REVISION,
    catalog.CONTRACT,
    catalog.FULL_SHA256,
    catalog.COMPACT_SHA256,
    digest("observation access"),
)


def _plan(writer: Transition) -> ObservationValidityUpgrade:
    base = hosted(prior._AFTER, _AFTER, adapter_pin(writer))
    return ObservationValidityUpgrade(**vars(base), history=prior._HISTORY)


def test_only_sc176_can_claim_this_pair(tmp_path: Path) -> None:
    writer = Transition()
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "validity", plan)
    assert plan.before.revision == "r6rp0206"
    assert auth.scope.successor == plan.after.revision == "r6ov0207"
    plan.validate(auth)
    changed = replace(prior._HISTORY, sources=digest("other"))
    with pytest.raises(Denied):
        replace(plan, history=changed).validate(auth)
    for i, wrong in enumerate(
        (
            hosted(plan.before, _AFTER, plan.plan),
            ReviewPreparationUpgrade(**vars(plan)),
            ObservationValidityUpgrade(**vars(prior._plan(writer))),
            replace(plan, before=replace(plan.before, compact=digest("different"))),
            replace(plan, after=replace(_AFTER, full=digest("different"))),
        )
    ):
        other = writer.bind(tmp_path / f"wrong-{i}", wrong)
        with pytest.raises(Denied):
            Coordinator(TARGET, other, wrong, writer, scope_pin=other.scope.key)
        assert not other.events
    proof = Reconciliation(*(digest(i) for i in range(8)))
    rebound = replace(plan, recovery=digest(asdict(proof)))
    other = writer.bind(tmp_path / "retry", rebound)
    with pytest.raises(Denied):
        Coordinator(
            TARGET,
            other,
            rebound,
            writer,
            scope_pin=other.scope.key,
            reconciliation=proof,
        )
    assert not other.events and not writer.writes and not writer.reads


@pytest.mark.parametrize(
    "fault",
    ["none", "unconsumed", "replaced-transaction", "lost-ack", "sc175-proof", "replay"],
)
def test_one_write_and_owner_proof_bound_to_plan_ticket_and_cut(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    c = _connection()
    config = Config()
    config.attributes["connection"] = c
    identity = c.exec_driver_sql.return_value.one
    identity.return_value = (*prior._LOGIN, prior._AFTER.revision)
    installed, verified = Mock(), Mock()
    monkeypatch.setattr(upgrade, "require_installed", installed)
    monkeypatch.setattr(upgrade, "verify_readback", verified)

    changes: list[ObservationValidityWrite] = []
    rejected: list[UUID] = []
    incomplete = fault in ("unconsumed", "replaced-transaction")

    def stamp(cfg: Config, revision: str) -> None:
        assert revision == _AFTER.revision and REVIEW_PREPARATION not in cfg.attributes
        change = cfg.attributes.pop(OBSERVATION_VALIDITY)
        assert type(change) is ObservationValidityWrite and change.plan is plan
        if fault != "unconsumed":
            change.consume(c)
            with pytest.raises(Denied):
                change.consume(c)
        if fault == "replaced-transaction":
            c.get_transaction.return_value = object()
        identity.return_value = (*prior._LOGIN, revision)
        changes.append(change)

    monkeypatch.setattr(command, "upgrade", stamp)

    def handoff(action: str, ticket: UUID, until: datetime) -> None:
        if action != "upgrade":
            return
        old = ReviewPreparationWrite(
            prior._plan(writer), auth, TARGET, ticket, until, c, c.get_transaction()
        )
        with pytest.raises(Denied), auth._review_preparation(old):
            pytest.fail("SC175 cannot consume this ticket")
        with (
            pytest.raises(Denied),
            auth._observation_validity(cast(ObservationValidityWrite, old)),
        ):
            pytest.fail("Wrong write type")
        apply = plan.apply_observation_validity
        config.attributes[REVIEW_PREPARATION] = old
        with pytest.raises(Denied):
            apply(config, auth, TARGET, ticket, until)
        del config.attributes[REVIEW_PREPARATION]
        assert not auth.review_preparation_bound and not auth.observation_validity_bound
        c.exec_driver_sql.assert_not_called()
        with pytest.raises(Denied):
            auth.finish(ticket, Outcome.ACK)
        try:
            apply(config, auth, TARGET, ticket, until)
        except Denied:
            assert incomplete and not auth.observation_validity_checked(ticket)
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.ACK)
            with pytest.raises(Denied):
                apply(config, auth, TARGET, ticket, until)
            rejected.append(ticket)
            raise
        installed.assert_called_once_with(c, prior._HISTORY, until)
        assert auth.observation_validity_checked(ticket)
        assert not auth.review_preparation_checked(ticket)

    cuts = ("conservation", "readiness", "final")
    proofs: list[str] = []

    class OwnerWriter(_Writer):
        async def observe(self, role: Role, until: datetime) -> Observation:
            row = await super().observe(role, until)
            ticket, step = auth.in_flight(TARGET, role, until)
            if step not in cuts:
                return row
            reader = _connection()
            reader.exec_driver_sql.return_value.one.return_value = (
                TARGET.database,
                TARGET.owner,
                True,
                "repeatable read",
                "on",
                101 + cuts.index(step),
                _AFTER.revision,
            )
            with pytest.raises(Denied):
                auth.finish(ticket, Outcome.OK)
            check_old = prior._plan(self).confirm_review_preparation
            with pytest.raises(Denied):
                check_old(reader, auth, TARGET, until)
            reader.exec_driver_sql.assert_not_called()
            proof = plan.confirm_observation_validity(reader, auth, TARGET, until)
            verified.assert_called_with(reader, prior._HISTORY, until, step)
            assert auth.observed_validity(ticket, step, plan.receipt(), proof)
            assert not auth.observed_preparation(ticket, step, plan.receipt(), proof)
            with pytest.raises(Denied):
                plan.confirm_observation_validity(reader, auth, TARGET, until)
            proofs.append(proof)
            if fault == "sc175-proof":
                return ReviewPreparationObservation(
                    **vars(row), preparation_proof=proof
                )
            if fault == "replay":
                proof = proofs[0]
            return ObservationValidityObservation(**vars(row), validity_proof=proof)

        async def change(
            self, action: str, ticket: UUID, previous: Observation, until: datetime
        ) -> Verified | None:
            return await super().change(action, ticket, previous, until)

    writer = OwnerWriter(handoff, "upgrade" if fault == "lost-ack" else "")
    plan = _plan(writer)
    auth = writer.bind(tmp_path / "validity", plan)
    run = Coordinator(TARGET, auth, plan, writer, scope_pin=auth.scope.key)
    if fault == "none":
        assert asyncio.run(run.run()).connections == 10
        assert writer.writes == ["pause", "suspend", "upgrade", "resume", "restore"]
        assert len(proofs) == 3
    else:
        with pytest.raises(Denied):
            asyncio.run(run.run())
        last = auth.events[-1]
        assert last.role is Role.OWNER
        if incomplete or fault == "lost-ack":
            assert run.uncertain == "upgrade" and not proofs
            assert (last.action, last.outcome) == ("reconcile", Outcome.OK)
            assert run.last_read is not None
            assert run.last_read.catalog == (plan.before if incomplete else _AFTER)
        else:
            expected = 2 if fault == "replay" else 1
            assert len(proofs) == expected and run.uncertain is None
            assert (last.action, last.outcome) == (cuts[expected - 1], Outcome.DENIED)
        expected_writes = ["pause", "suspend"]
        if not incomplete:
            expected_writes.append("upgrade")
        if fault == "replay":
            expected_writes.append("resume")
        assert writer.writes == expected_writes
    assert len(set(proofs)) == verified.call_count == len(proofs)
    assert auth.revoked and auth.observation_validity_bound
    assert not auth.review_preparation_bound and config.attributes == {"connection": c}
    assert len(changes) == 1 and changes[0].used == (fault != "unconsumed")
    assert rejected == ([changes[0].ticket] if incomplete else [])
    assert installed.call_count == int(not incomplete)
    outcomes = [e.outcome for e in auth.events if e.action == "upgrade" and e.outcome]
    uncertain = incomplete or fault == "lost-ack"
    assert outcomes == [Outcome.UNKNOWN if uncertain else Outcome.ACK]
    c.commit.assert_not_called()
    c.rollback.assert_not_called()
