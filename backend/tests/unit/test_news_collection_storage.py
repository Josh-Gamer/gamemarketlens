"""C journal boundary checks; mock SQL is not PostgreSQL transaction acceptance."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.sources.steam_news_source import NEWS_SECONDS
from game_market_intel.storage.postgresql import news_collection as repository
from game_market_intel.storage.postgresql import news_collection_commands as commands
from game_market_intel.storage.postgresql import (
    news_collection_registration as registration,
)
from game_market_intel.storage.postgresql import news_collection_schema as schema
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_automatic_news_binding import derive
    from test_automatic_research_planning import compile
    from test_saved_news import Fixture, fixture
else:
    from tests.unit.test_automatic_news_binding import derive
    from tests.unit.test_automatic_research_planning import compile
    from tests.unit.test_saved_news import Fixture, fixture


def journal(
    kind: Literal["reviewed", "identity"] = "reviewed",
) -> tuple[Fixture, NewsCollectionRun]:
    case = fixture(kind)
    binding = case.value.binding
    plan = binding.plan
    return case, NewsCollectionRun(
        run_id=UUID(int=703),
        owner_user_id=case.value.owner_user_id,
        attempt_id=case.value.attempt_id,
        request_sha256=case.value.request_sha256,
        report_id=binding.original.report_id,
        original_sha256=binding.original.content_sha256,
        execution_sha256=binding.execution_sha256,
        binding_sha256=binding.sha256,
        binding=binding,
        collection_receipts=tuple(
            NewsCollectionReceipt(
                source_sha256=fingerprint(source.model_dump(mode="json")),
                updated_at=binding.created_at,
            )
            for source in plan.sources
        )
        if plan is not None
        else (),
        state="collecting",
        revision=1,
        created_at=binding.created_at,
        updated_at=binding.created_at,
        source_deadline_at=binding.created_at
        + timedelta(seconds=plan.collection_seconds if plan is not None else 0),
        closed_at=None,
    )


def changed(run: NewsCollectionRun, **values: object) -> NewsCollectionRun:
    return NewsCollectionRun.model_validate({**run.model_dump(), **values})


def repo(
    run: NewsCollectionRun,
) -> tuple[repository.PostgresqlNewsCollectionRepository, Mock, Mock]:
    session, active = Mock(spec=Session), Mock()
    session.execute.return_value.scalar_one.return_value = run.model_dump(mode="json")
    return (
        repository.PostgresqlNewsCollectionRepository(
            session, run.owner_user_id, active
        ),
        session,
        active,
    )


@pytest.mark.parametrize("kind", ["reviewed", "identity"])
def test_registration_uses_exact_source_bytes(
    kind: Literal["reviewed", "identity"],
) -> None:
    case, run = journal(kind)
    owner, session, active = repo(run)
    assert owner.register(case.evidence.context, run.run_id, run.binding) == run
    values = session.execute.call_args.args[1]
    assert values["binding"] == canonical(run.binding)
    assert hashlib.sha256(values["binding"]).hexdigest() == run.binding_sha256
    assert tuple(hashlib.sha256(raw).hexdigest() for raw in values["sources"]) == tuple(
        row.source_sha256 for row in run.collection_receipts
    )
    active.assert_called_once_with()
    session.commit.assert_not_called()


def test_registration_rejects_foreign_context_and_result() -> None:
    case, run = journal("identity")
    owner, session, _ = repo(run)
    foreign = type(case.evidence.context)(
        UUID(int=999), run.attempt_id, run.request_sha256
    )
    with pytest.raises(ResearchCostUnavailable):
        owner.register(foreign, run.run_id, run.binding)
    session.execute.assert_not_called()
    session.execute.return_value.scalar_one.return_value = changed(
        run, owner_user_id=UUID(int=999)
    ).model_dump(mode="json")
    with pytest.raises(ResearchCostUnavailable):
        owner.register(case.evidence.context, run.run_id, run.binding)


@pytest.mark.parametrize("state", ["reserved", "dispatched", "returned", "settled"])
def test_known_does_not_mean_missing_or_merely_settled_source(state: str) -> None:
    _, run = journal()
    first = run.collection_receipts[0]
    observation = CollectionObservation(
        status_code=200, received_bytes=20, body_complete=True, elapsed_ms=1
    )
    if state != "reserved":
        first = first.advance("dispatched", run.updated_at)
    if state in {"returned", "settled"}:
        first = first.advance("returned", run.updated_at, observation=observation)
    if state == "settled":
        first = first.advance("settled", run.updated_at)
    with pytest.raises(ValueError, match="unknown outcomes"):
        changed(
            run,
            state="known",
            closed_at=run.updated_at,
            collection_receipts=(first, *run.collection_receipts[1:]),
        )


def test_empty_or_known_source_journal_is_not_publication() -> None:
    _, empty = journal("identity")
    assert (
        changed(empty, state="known", closed_at=empty.updated_at).collection_receipts
        == ()
    )
    _, run = journal()
    rows = tuple(
        row.release("source_queue_busy", run.updated_at)
        for row in run.collection_receipts
    )
    known = changed(
        run, state="known", closed_at=run.updated_at, collection_receipts=rows
    )
    assert not hasattr(known, "result") and not hasattr(known, "artifact")
    assert all(row.spent_usd_nano is None for row in known.collection_receipts)


def test_unknown_dispatch_cannot_be_closed_as_failed_or_redispatched() -> None:
    _, run = journal()
    first = run.collection_receipts[0].advance("dispatched", run.updated_at)
    rows = (first, *run.collection_receipts[1:])
    with pytest.raises(ValueError, match="unknown outcomes"):
        changed(run, state="failed", closed_at=run.updated_at, collection_receipts=rows)
    pending = changed(
        run, state="uncertain", closed_at=run.updated_at, collection_receipts=rows
    )
    owner, session, _ = repo(pending)
    with pytest.raises(ValueError, match="no retry"):
        owner.command(pending, "dispatch", source_index=0)
    session.execute.assert_not_called()


def test_command_checks_revision_and_transition_without_commit() -> None:
    _, before = journal()
    when = before.updated_at + timedelta(seconds=1)
    after = changed(
        before,
        revision=2,
        updated_at=when,
        collection_receipts=(
            before.collection_receipts[0].advance("dispatched", when),
            *before.collection_receipts[1:],
        ),
    )
    owner, session, _ = repo(after)
    assert owner.command(before, "dispatch", source_index=0) == after
    values = session.execute.call_args.args[1]
    assert values["revision"] == 1 and values["binding"] == before.binding_sha256
    assert values["index"] == 0 and values["payload"] is None
    session.commit.assert_not_called()
    session.execute.return_value.scalar_one.return_value = changed(
        after, revision=3
    ).model_dump(mode="json")
    with pytest.raises(ResearchCostUnavailable):
        owner.command(before, "dispatch", source_index=0)


@pytest.mark.parametrize("status", [400, 401, 403])
def test_permission_request_errors_cannot_be_ordinary_loss(status: int) -> None:
    _, run = journal()
    first = (
        run.collection_receipts[0]
        .advance("dispatched", run.updated_at)
        .advance(
            "returned",
            run.updated_at,
            observation=CollectionObservation(
                status_code=status, received_bytes=0, body_complete=False, elapsed_ms=1
            ),
        )
        .advance("settled", run.updated_at)
    )
    run = changed(run, collection_receipts=(first, *run.collection_receipts[1:]))
    owner, session, _ = repo(run)
    with pytest.raises(ValueError, match="permission or request"):
        owner.command(
            run, "ordinary_failure", source_index=0, reason="news_response_invalid"
        )
    session.execute.assert_not_called()


def test_read_checks_current_authorization_and_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, run = journal("identity")
    proof = Mock()
    monkeypatch.setattr(repository, "require_transaction_authorization", proof)
    owner, session, _ = repo(run)
    assert owner.read(run.report_id, run.run_id) == run
    proof.assert_called_once_with(session, run.owner_user_id)

    session.execute.return_value.scalar_one.return_value = changed(
        run, owner_user_id=UUID(int=999)
    ).model_dump(mode="json")
    with pytest.raises(ResearchCostUnavailable):
        owner.read(run.report_id, run.run_id)


@pytest.mark.parametrize("kind", ["reviewed", "identity"])
def test_successor_without_b_collection_keeps_exact_v1_binding(
    kind: Literal["reviewed", "identity"],
) -> None:
    case, prior = journal(kind)
    policy = case.evidence.execution.policy.model_dump()
    policy.update(
        profile_permission=None,
        history_permission=None,
        source_charge=None,
        maximum_comparisons=0,
    )
    policy["news"]["maximum_subjects"] = 1
    execution = compile(UniformResearchPolicy.model_validate(policy), game=1)
    binding = derive(execution, case.canonical)
    assert execution.version == "automatic-research-plan-v5"
    assert binding.version == "automatic-news-binding-v1"
    plan = binding.plan
    run = changed(
        prior,
        binding=binding,
        binding_sha256=binding.sha256,
        execution_sha256=binding.execution_sha256,
        collection_receipts=tuple(
            NewsCollectionReceipt(
                source_sha256=fingerprint(source.model_dump(mode="json")),
                updated_at=binding.created_at,
            )
            for source in plan.sources
        )
        if plan is not None
        else (),
        source_deadline_at=binding.created_at
        + timedelta(seconds=plan.collection_seconds if plan is not None else 0),
    )
    owner, session, _ = repo(run)
    assert owner.register(case.evidence.context, run.run_id, binding) == run
    assert session.execute.call_args.args[1]["binding"] == canonical(binding)
    assert "('automatic-news-binding-v1','automatic-news-binding-v2')" in (
        registration.REGISTER
    )


def test_dispatch_guards_precede_locks_without_gating_late_returns() -> None:
    command = commands.COMMAND
    fresh = "IF gmi.require_automatic_news_binding("
    source = "IF gmi.require_product_job_source("
    owner = "PERFORM user_id FROM gmi.users"
    locked = "SELECT * INTO item FROM gmi.news_collection_runs"
    assert command.index(fresh) < command.index(source) < command.index(owner)
    assert command.index(owner) < command.index(locked)
    assert command.count(fresh) == 1
    assert "IF p_action='dispatch' THEN" in command[: command.index(fresh)]
    assert "FOR UPDATE" not in command[: command.index(fresh)]
    assert "END IF;\n        IF gmi.require_product_job_source" in command
    assert "item.attempt_id IS DISTINCT FROM dispatch_attempt" in command
    assert "item.binding_content IS DISTINCT FROM dispatch_binding" in command
    assert "item.binding_sha256 IS DISTINCT FROM dispatch_hash" in command
    late = command.split("ELSIF p_action='return' THEN", 1)[1]
    assert "require_automatic_news_binding" not in late
    assert "password_business_guard" not in late
    assert registration.REGISTER.index(fresh) < registration.REGISTER.index(
        "IF gmi.require_product_job_execution("
    )


def test_sql_candidates_keep_pending_guards_and_restricted_acl() -> None:
    assert (
        registration.BINDING_GUARD
        == "require_automatic_news_binding(uuid,uuid,uuid,bytea)"
    )
    assert (
        "to_regprocedure('gmi.require_automatic_news_binding" in registration.REGISTER
    )
    assert (
        "gmi.require_product_job_source(p_owner,p_run,'news') IS DISTINCT FROM true"
        in commands.COMMAND
    )
    assert (
        "gmi.source_dispatch_guard(p_owner,p_run,'steam','report','news-'"
        in commands.COMMAND
    )
    assert "item.revision IS DISTINCT FROM p_revision" in commands.COMMAND
    assert "row->>'state' IS DISTINCT FROM 'reserved'" in commands.COMMAND
    assert "status IN (400,401,403)" in commands.COMMAND
    assert "'projection'" not in commands.COMMAND
    assert "permitted_items" not in commands.COMMAND
    assert "INSERT INTO gmi.news_collection_events" in commands.COMMAND
    assert "DELETE FROM" not in commands.COMMAND
    assert "UPDATE gmi.news_collection_events" not in commands.COMMAND
    assert "98*cardinality(p_sources)" in registration.REGISTER
    assert SOURCE_WAIT_SECONDS + NEWS_SECONDS == 98
    grants = "\n".join(schema.security_statements())
    assert "FORCE ROW LEVEL SECURITY" in grants
    assert (
        "GRANT UPDATE(collection_receipts,state,revision,updated_at,closed_at)"
        in grants
    )
    assert "DELETE" not in grants and "TO gmi_application" not in grants
    assert "credential_digest" not in schema.PROJECTION.split("||")[1]
    assert grants.count("REVOKE ALL ON FUNCTION") == 3
    for sql in (registration.REGISTER, commands.COMMAND, schema.READ):
        assert "SECURITY DEFINER" in sql
        assert "SET search_path=pg_catalog,gmi,pg_temp" in sql
    assert "source_deadline_at" not in schema.READ and "FOR UPDATE" not in schema.READ
