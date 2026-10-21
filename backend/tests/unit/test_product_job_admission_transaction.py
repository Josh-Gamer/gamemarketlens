"""Identity locks end before quoting; atomic admission retains every gate."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.product_jobs import ProductJobAccepted, ProductJobRejected
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.research_reports.trial_policy import ResearchTrialConfiguration
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_joint_game_evidence import scope
    from test_joint_neutral_identity import neutral_scope
    from test_private_window_clock_lead import NOW, OWNER, TRIAL, window
    from test_product_job_start import service, visible
else:
    from tests.unit.test_joint_game_evidence import scope
    from tests.unit.test_joint_neutral_identity import neutral_scope
    from tests.unit.test_private_window_clock_lead import NOW, OWNER, TRIAL, window
    from tests.unit.test_product_job_start import service, visible


@pytest.mark.parametrize(
    "outcome",
    [
        "new",
        "refused",
        "raced_replay",
        "unknown_prepare_commit",
        "unknown_admit_commit",
        "invalid_input",
        "post_prepare_replay",
        "post_prepare_conflict",
        "authority_changed",
    ],
)
def test_identity_locks_end_before_quote_and_acceptance_is_atomic(outcome: str) -> None:
    _, identity, claim, _ = service()
    _, admission, _, _ = service()
    identity.product_jobs.preflight.return_value = None
    admission.product_jobs.preflight.return_value = None
    events: list[str] = []

    def committed() -> None:
        events.append("prepared")
        if outcome == "unknown_prepare_commit":
            raise PersistenceUnavailableError()

    def released(*_args: object) -> Literal[False]:
        events.append("released")
        return False

    def factory(_owner: UUID) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        if not events:
            return identity
        assert events == ["prepared", "released"]
        return admission

    identity.commit.side_effect = committed
    identity.__exit__.side_effect = released
    owned = Mock(side_effect=factory)
    jobs = OwnedProductJobService(owned)
    prepare = Mock(return_value=claim.stored)
    if outcome == "refused":
        admission.product_jobs.admit.return_value = ProductJobRejected(
            accepted=False, reason="queue_full"
        )
    elif outcome == "raced_replay":
        admission.product_jobs.admit.return_value = ProductJobAccepted(
            accepted=True, replayed=True, job=visible(claim)
        )
    elif outcome == "unknown_admit_commit":
        admission.commit.side_effect = PersistenceUnavailableError()
    elif outcome == "invalid_input":
        prepare.side_effect = JointStop("identity_admission")
    elif outcome == "post_prepare_replay":
        admission.product_jobs.preflight.return_value = ProductJobAccepted(
            accepted=True, replayed=True, job=visible(claim)
        )
    elif outcome == "post_prepare_conflict":
        admission.product_jobs.preflight.side_effect = PersistenceConflictError()
    elif outcome == "authority_changed":
        admission.research_cost.policy.side_effect = PersistenceValidationError()
    failed = outcome in {
        "unknown_prepare_commit",
        "unknown_admit_commit",
        "invalid_input",
        "post_prepare_conflict",
        "authority_changed",
    }
    if failed:
        with pytest.raises(
            (
                PersistenceUnavailableError,
                PersistenceConflictError,
                PersistenceValidationError,
                JointStop,
            )
        ):
            jobs.accept_report_request(claim.context, prepare)
    else:
        result = jobs.accept_report_request(claim.context, prepare)
        expected = (
            admission.product_jobs.preflight.return_value
            if outcome == "post_prepare_replay"
            else admission.product_jobs.admit.return_value
        )
        assert result == expected
    second = outcome not in {"invalid_input", "unknown_prepare_commit"}
    quoting = second and outcome not in {"post_prepare_replay", "post_prepare_conflict"}
    admitting = quoting and outcome != "authority_changed"
    prepare.assert_called_once_with(identity)
    assert owned.call_count == 1 + int(second)
    assert identity.commit.call_count == int(outcome != "invalid_input")
    identity.__exit__.assert_called_once()
    assert admission.product_jobs.preflight.call_count == int(second)
    assert admission.research_cost.policy.call_count == int(quoting)
    assert admission.daily_products.prepare_automatic.call_count == int(admitting)
    assert admission.product_jobs.admit.call_count == int(admitting)
    assert admission.commit.call_count == int(
        outcome in {"new", "unknown_admit_commit"}
    )
    assert admission.rollback.call_count == int(
        outcome in {"refused", "raced_replay", "post_prepare_replay"}
    )
    identity.product_jobs.admit.assert_not_called()
    identity.research_cost.policy.assert_not_called()
    for uow in (identity, admission):
        uow.daily_products.reserve_automatic.assert_not_called()
        uow.product_jobs.start.assert_not_called()


@pytest.mark.parametrize(
    "outcome", ["replay", "wrong_kind", "hash_conflict", "foreign_owner"]
)
def test_replay_never_reprepares_input_or_refreshes_quote(outcome: str) -> None:
    jobs, uow, claim, _ = service()
    status = visible(claim)
    if outcome == "wrong_kind":
        status = status.model_copy(update={"kind": "translation"})
    prior = ProductJobAccepted(accepted=True, replayed=True, job=status)
    uow.product_jobs.preflight.return_value = prior
    if outcome == "hash_conflict":
        uow.product_jobs.preflight.side_effect = PersistenceConflictError()
    elif outcome == "foreign_owner":
        uow.owner_user_id = UUID(int=991)
    prepare = Mock(side_effect=AssertionError("Expired input must not be resolved."))
    if outcome == "replay":
        assert jobs.accept_report_request(claim.context, prepare) == prior
        uow.rollback.assert_called_once()
    else:
        with pytest.raises((PersistenceConflictError, PersistenceValidationError)):
            jobs.accept_report_request(claim.context, prepare)
    prepare.assert_not_called()
    uow.commit.assert_not_called()
    uow.product_jobs.admit.assert_not_called()
    uow.research_cost.policy.assert_not_called()
    uow.daily_products.prepare_automatic.assert_not_called()


@pytest.mark.parametrize("phase", ["before_identity", "before_quote"])
@pytest.mark.parametrize(
    "reason", ["queue_full", "owner_busy", "closed", "acceptance_rate", "owner_rate"]
)
def test_capacity_refusal_skips_unneeded_preparation_and_never_reserves(
    phase: Literal["before_identity", "before_quote"],
    reason: Literal[
        "queue_full", "owner_busy", "closed", "acceptance_rate", "owner_rate"
    ],
) -> None:
    _, identity, claim, _ = service()
    _, admission, _, _ = service()
    refusal = ProductJobRejected(accepted=False, reason=reason)
    target = identity if phase == "before_identity" else admission
    target.product_jobs.preflight.return_value = refusal
    owned = Mock(side_effect=[identity, admission])
    jobs = OwnedProductJobService(owned)
    prepare = Mock(return_value=claim.stored)
    assert jobs.accept_report_request(claim.context, prepare) == refusal
    second = phase == "before_quote"
    assert owned.call_count == 1 + int(second)
    assert prepare.call_count == int(second)
    assert identity.commit.call_count == int(second)
    admission.commit.assert_not_called()
    target.rollback.assert_called_once()
    for uow in (identity, admission):
        uow.research_cost.policy.assert_not_called()
        uow.daily_products.prepare_automatic.assert_not_called()
        uow.daily_products.reserve_automatic.assert_not_called()
        uow.product_jobs.admit.assert_not_called()
        uow.product_jobs.start.assert_not_called()


@pytest.mark.parametrize("source", ["IGDB", "Wikidata", "Steam"])
@pytest.mark.parametrize(
    "failure",
    [
        "none",
        "owner",
        "closed",
        "future_window",
        "config",
        "revoked",
        "future_identity",
        "expired_finite",
        "neutral_finite",
        "unavailable",
    ],
)
def test_selection_uses_existing_strict_receipts_without_own_commit(
    source: Literal["IGDB", "Wikidata", "Steam"], failure: str
) -> None:
    receipt = window(lead=0)
    configuration = ResearchTrialConfiguration(
        version=receipt.version, trial_id=TRIAL, owner_user_id=OWNER
    )
    value = scope(at=NOW) if source == "IGDB" else neutral_scope(source)
    manifest = JointIdentityManifest(
        manifest_id=UUID(int=201),
        scope=value,
        verified_at=NOW,
        expires_at=NOW + timedelta(hours=1),
    )
    if failure == "closed":
        receipt = receipt.model_copy(update={"closed": True})
    elif failure == "future_window":
        receipt = window(lead=1)
    elif failure == "config":
        configuration = configuration.model_copy(update={"trial_id": UUID(int=993)})
    elif failure == "revoked":
        manifest = manifest.model_copy(update={"revoked": True})
    elif failure == "future_identity":
        manifest = manifest.model_copy(
            update={"verified_at": NOW + timedelta(seconds=1)}
        )
    elif failure in {"expired_finite", "neutral_finite"}:
        receipt = window(lead=0, private=False)
        configuration = configuration.model_copy(update={"version": receipt.version})
        if failure == "expired_finite":
            manifest = manifest.model_copy(
                update={
                    "verified_at": NOW - timedelta(hours=2),
                    "expires_at": NOW - timedelta(hours=1),
                }
            )
    uow = MagicMock(spec=PostgresqlAuthenticatedPersistenceUnitOfWork)
    uow.owner_user_id = UUID(int=994) if failure == "owner" else OWNER
    raw_window = {"outcome": "available", "window": receipt.model_dump(mode="json")}
    raw_manifest = {
        "outcome": "available",
        "private_access": receipt.private_access,
        "manifest": manifest.model_dump(mode="json"),
    }
    if failure == "unavailable":
        raw_manifest = {"outcome": "unavailable"}
    uow.research_trial.command.side_effect = [raw_window, raw_manifest]
    factory, wait = Mock(), Mock()
    admission = ResearchTrialAdmission(factory, TRIAL, clock=lambda: NOW, wait=wait)
    selected = selection_for_scope(value)
    denied = failure != "none" and not (
        failure == "neutral_finite" and source == "IGDB"
    )
    if denied:
        with pytest.raises((JointStop, ValueError)):
            admission.selection_in(uow, OWNER, selected, configuration)
    else:
        assert admission.selection_in(uow, OWNER, selected, configuration) == manifest
        calls = uow.research_trial.command.call_args_list
        assert calls[0].args == (TRIAL, "window", "read", {})
        document = json.loads(calls[1].args[3]["document"])
        assert document["revision"] == selected.research_object_revision
        assert document["selected_title"] == selected.selected_title
        assert document.get("igdb_id") == (
            int(value.research_object.canonical_source_id) if source == "IGDB" else None
        )
        assert document.get("canonical_source") == (
            source if source != "IGDB" else None
        )
    factory.assert_not_called()
    wait.assert_not_called()
    uow.commit.assert_not_called()
    uow.rollback.assert_not_called()


def test_runtime_keeps_finite_trial_owner_gate_before_shared_identity_read() -> None:
    _, uow, claim, _ = service()
    command = claim.stored.command
    assert isinstance(command, ReportJobCommand)
    trial = MagicMock(spec=BffTrialResearch)
    trial.admission = Mock(spec=ResearchTrialAdmission)
    trial.configuration = ResearchTrialConfiguration(
        trial_id=TRIAL, owner_user_id=UUID(int=995)
    )
    trial.require_owner.side_effect = lambda who: BffTrialResearch.require_owner(
        trial, who
    )
    with pytest.raises(JointStop):
        BffTrialResearch.validated_identity_in(
            trial,
            uow,
            claim.context.owner_user_id,
            selection_for_scope(command.identity.scope),
        )
    trial.admission.selection_in.assert_not_called()
