"""Inactive C atomic start verification on an admitted, isolated SC42 predecessor."""

from sqlalchemy import text

from game_market_intel.storage.postgresql import (
    native_language_saved_reference as native_language_ref,
)
from game_market_intel.storage.postgresql import news_absence_publication as absence
from game_market_intel.storage.postgresql import (
    news_binding_authority as news_authority,
)
from game_market_intel.storage.postgresql import news_binding_derivation as news_derive
from game_market_intel.storage.postgresql import news_binding_values as news_values
from game_market_intel.storage.postgresql import news_execution_rules as rules
from game_market_intel.storage.postgresql import news_model_completion as news_complete
from game_market_intel.storage.postgresql import (
    news_model_continuation as news_continue,
)
from game_market_intel.storage.postgresql import news_model_cost as news_cost
from game_market_intel.storage.postgresql import (
    news_model_cost_recovery as news_recovery,
)
from game_market_intel.storage.postgresql import news_model_execution as news_execution
from game_market_intel.storage.postgresql import news_model_lifecycle as news_lifecycle
from game_market_intel.storage.postgresql import news_model_queue as news_queue
from game_market_intel.storage.postgresql import (
    news_model_reconciliation as news_reconcile,
)
from game_market_intel.storage.postgresql import news_model_records as news_records
from game_market_intel.storage.postgresql import news_plan_time as news_time
from game_market_intel.storage.postgresql import (
    news_projection_values as projection_values,
)
from game_market_intel.storage.postgresql import news_reviewed_publication as reviewed
from game_market_intel.storage.postgresql import news_source_schedule as news_source
from game_market_intel.storage.postgresql import (
    news_strategy_publication as news_strategy,
)
from game_market_intel.storage.postgresql import (
    product_job_collection_handoff as collection_handoff,
)
from game_market_intel.storage.postgresql import (
    product_job_news_handoff as news_handoff,
)
from game_market_intel.storage.postgresql import (
    product_job_phase_collection as collection,
)
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_handoff as handoff
from game_market_intel.storage.postgresql import product_job_phase_model as model_phase
from game_market_intel.storage.postgresql import (
    product_job_phase_original as original_phase,
)
from game_market_intel.storage.postgresql import (
    product_job_phase_resume as phase_resume,
)
from game_market_intel.storage.postgresql import (
    product_job_phase_source as source_phase,
)
from game_market_intel.storage.postgresql import product_job_phase_start as phase_start
from game_market_intel.storage.postgresql import (
    product_job_strategy_handoff as strategy_handoff,
)
from game_market_intel.storage.postgresql import (
    product_job_translation_handoff as translation_handoff,
)
from game_market_intel.storage.postgresql import (
    strategy_saved_reference as strategy_ref,
)
from game_market_intel.storage.postgresql import (
    translation_saved_reference as translation_ref,
)
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from tools.verification import c_phase_start_cases
from tools.verification.c_source_foundation_pg import install as install_foundation
from tools.verification.product_jobs_pg import function_inventory

NEWS_HELPERS = (
    (projection_values.SIGNATURE, projection_values.RETAIN),
    (original_phase.SIGNATURE, original_phase.BIND),
    (news_values.CANONICAL_SIGNATURE, news_values.CANONICAL),
    (news_values.TIME_SIGNATURE, news_values.TIME),
    (news_values.IDENTITY_SIGNATURE, news_values.IDENTITY),
    (news_derive.SIGNATURE, news_derive.DERIVE),
    (news_authority.SIGNATURE, news_authority.REQUIRE),
    (absence.KNOWN_SIGNATURE, absence.KNOWN),
    (news_handoff.REFERENCE_SIGNATURE, news_handoff.REFERENCE),
    (strategy_ref.SIGNATURE, strategy_ref.REFERENCE),
    (native_language_ref.SIGNATURE, native_language_ref.REFERENCE),
    (translation_ref.SIGNATURE, translation_ref.REFERENCE),
    (translation_handoff.SIGNATURE, translation_handoff.HANDOFF),
    (strategy_handoff.SIGNATURE, strategy_handoff.HANDOFF),
    (news_handoff.SIGNATURE, news_handoff.HANDOFF),
    (absence.PUBLISH_SIGNATURE, absence.PUBLISH),
    (absence.READ_SIGNATURE, absence.READ),
    (news_time.SIGNATURE, news_time.DEADLINE),
    (news_records.SIGNATURE, news_records.REQUIRE),
    (news_queue.SIGNATURE, news_queue.BIND),
    (news_cost.RESERVE_SIGNATURE, news_cost.RESERVE),
    (news_recovery.CLOSE_SIGNATURE, news_recovery.CLOSE),
    (news_continue.PROGRESS_SIGNATURE, news_continue.PROGRESS),
    (news_continue.KNOWN_SIGNATURE, news_continue.KNOWN),
    (news_continue.INPUT_SIGNATURE, news_continue.INPUT),
    (news_lifecycle.SIGNATURE, news_lifecycle.COMMAND),
    (news_complete.PROGRESS_SIGNATURE, news_complete.PROGRESS),
    (news_complete.KNOWN_SIGNATURE, news_complete.KNOWN),
    (news_complete.INPUT_SIGNATURE, news_complete.INPUT),
    (news_complete.SIGNATURE, news_complete.CAPTURE),
    (reviewed.SIGNATURE, reviewed.PUBLISH),
)

TRANSFORMS = {
    "register_automatic_original(uuid,uuid,uuid,bytea,bytea,jsonb)": (
        original_phase.registration
    ),
    "automatic_original_allowed(uuid,text,uuid,jsonb)": original_phase.authority,
    "competition_model_guard(uuid,text,uuid,text,text,jsonb,jsonb,bytea)": (
        lambda prior: news_strategy.competition(model_phase.competition(prior))
    ),
    news_strategy.COMMAND_SIGNATURE: news_strategy.command,
    "automatic_original_guard(uuid,text,uuid,text,text,jsonb,bytea)": (
        news_strategy.original
    ),
    "read_competition_collection(uuid,text,uuid)": collection.saved_read,
    (
        "append_automatic_candidates(uuid,uuid,text,"
        "bytea,jsonb,jsonb,bytea,bytea,bytea[])"
    ): collection.candidates,
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": (
        lambda prior: translation_ref.validation(
            strategy_ref.validation(
                news_handoff.validation(collection_handoff.validation(prior))
            )
        )
    ),
    "daily_product_attempt_immutable()": absence.immutable,
    "bind_automatic_research_plan(uuid,bytea)": lambda prior: coverage.bind(
        rules.bind(prior)
    ),
    "validate_automatic_product_state(jsonb)": rules.state,
    "daily_product_deadline(jsonb)": rules.budget_branch,
    "competition_product_budget_guard()": rules.budget_branch,
    "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)": (
        phase_start.start
    ),
    "product_job_transition_guard()": lambda previous: translation_handoff.transition(
        strategy_handoff.transition(
            news_handoff.transition(
                phase_resume.transition(
                    handoff.transition(phase_start.transition(previous))
                )
            )
        )
    ),
    "product_job_resumable(gmi.product_jobs)": (
        lambda prior: translation_handoff.resumable(
            strategy_handoff.resumable(
                news_handoff.resumable(phase_resume.eligible(prior))
            )
        )
    ),
    "product_job_authorization_state(gmi.product_jobs,boolean)": coverage.authorization,
    "reauthorize_product_job(uuid,uuid)": coverage.reauthorization,
    "resume_product_job(uuid,uuid,uuid,bigint)": phase_resume.resume,
    "daily_product_operation(uuid,uuid,text,text,uuid,boolean)": (
        lambda prior: news_queue.bind(model_phase.bind(prior))
    ),
    "require_product_job_operation(uuid,text,uuid,boolean)": (
        lambda prior: news_continue.operation(
            news_queue.operation(model_phase.operation(prior))
        )
    ),
    "model_queue_command(uuid,text,uuid,text)": news_queue.queue,
    "daily_product_operations_fenced(uuid,uuid)": lambda prior: news_recovery.fenced(
        news_queue.fenced(prior)
    ),
    "guard_model_risk_reservation()": news_recovery.risk,
    "guard_model_queue()": news_recovery.queue,
    "reap_model_queue()": lambda prior: news_execution.reap(news_recovery.reap(prior)),
    "inspect_model_cost_recovery(text,uuid)": news_reconcile.inspect,
    "reconcile_model_cost(text,uuid,text,text,jsonb)": news_reconcile.reconcile,
    "reconcile_bound_model_cost(text,uuid,text,text,jsonb)": news_reconcile.reconcile,
    "claim_model_recovery(uuid)": news_reconcile.pending,
    "next_model_recovery()": news_reconcile.pending,
    "synchronize_closed_daily_product(uuid,uuid)": news_reconcile.close,
    "reap_daily_products(uuid)": news_reconcile.expiry,
    "model_execution_item(uuid,text,uuid)": news_execution.item,
    "record_model_execution(uuid,text,uuid,text,jsonb,jsonb)": news_execution.record,
    "release_model_execution(uuid,text,uuid)": news_execution.release,
    "record_bound_daily_product(uuid,uuid,text,text,uuid,text,jsonb,bigint)": (
        news_execution.completion
    ),
    "require_product_job_source(uuid,uuid,text)": lambda prior: news_source.source(
        source_phase.source(prior)
    ),
    "source_parent_deadline(uuid,uuid,text)": news_source.parent,
    "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)": (
        news_source.command
    ),
    "register_automatic_collection(uuid,uuid,uuid,bytea,jsonb,bytea,bytea)": (
        collection.target
    ),
    (
        "register_competition_collection"
        "(uuid,text,uuid,uuid,text,text,text,jsonb,boolean)"
    ): collection.registration,
    "automatic_collection_allowed(uuid,uuid,uuid,jsonb)": collection.authority,
    "competition_collection_command(uuid,text,uuid,text,text,text,jsonb,bytea)": (
        collection.command
    ),
}
RECOVERY_CONSTRAINTS = (
    news_queue.CONSTRAINTS + news_execution.CONSTRAINTS + news_reconcile.CONSTRAINTS
)
CONSTRAINT = text(
    "SELECT pg_get_constraintdef(k.oid) FROM pg_constraint k "
    "JOIN pg_class t ON t.oid=k.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace "
    "WHERE k.conname='daily_product_attempts_state_check2' "
    "AND n.nspname='gmi' AND t.relname='daily_product_attempts'"
)
COLLECTION_CONSTRAINT = text(
    "SELECT pg_get_constraintdef(k.oid) FROM pg_constraint k "
    "JOIN pg_class t ON t.oid=k.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace "
    "WHERE k.conname='collection_plan_version' "
    "AND n.nspname='gmi' AND t.relname='competition_collection_runs'"
)
SOURCE_CONSTRAINT = text(
    "SELECT pg_get_constraintdef(k.oid) FROM pg_constraint k "
    "JOIN pg_class t ON t.oid=k.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace "
    "WHERE k.conname='source_turns_step_check' "
    "AND n.nspname='gmi' AND t.relname='source_turns'"
)


HISTORY_CONSTRAINT = text(
    "SELECT pg_get_constraintdef(k.oid) FROM pg_constraint k "
    "JOIN pg_class t ON t.oid=k.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace "
    "WHERE n.nspname='gmi' AND t.relname='competition_collection_events' "
    "AND k.conname='competition_collection_events_action_check'"
)


def verify(
    engine,
    proof,
    root_fixture,
    renewal_proof,
    *,
    profile_counts=(0, 1, 4),
    translate=False,
):
    if (
        not profile_counts
        or tuple(sorted(set(profile_counts))) != profile_counts
        or any(
            type(value) is not int or value not in (0, 1, 4) for value in profile_counts
        )
    ):
        raise ValueError("Select the existing bounded profile cases.")
    passed = []
    with engine.connect() as c:
        admit_artwork_catalog(c)
        original = function_inventory(c)
        constraint = c.scalar(CONSTRAINT)
        assert "<= 5" in constraint
        collection_constraint = c.scalar(COLLECTION_CONSTRAINT)
        source_constraint = c.scalar(SOURCE_CONSTRAINT)
        history_constraint = c.scalar(HISTORY_CONSTRAINT)
        assert history_constraint and "source_timeout" not in history_constraint
        queue_constraints = c.execute(
            text(
                "SELECT conname,pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE connamespace='gmi'::regnamespace AND conname=ANY(:names) "
                "ORDER BY conname"
            ),
            dict(names=list(RECOVERY_CONSTRAINTS)),
        ).all()
        assert len(queue_constraints) == 7
        assert all("news" not in row[1] for row in queue_constraints)
        assert "news-" not in source_constraint
        assert "strategic-competition-plan-v6" in collection_constraint
        assert "strategic-competition-plan-v7" not in collection_constraint
        c.rollback()
        tx = c.begin()
        try:
            install_foundation(c)
            assert "source_timeout" in c.scalar(HISTORY_CONSTRAINT)
            assert "source_failure" in c.scalar(HISTORY_CONSTRAINT)
            previous = function_inventory(c)
            definitions = {
                key: transform(previous[key][0])
                for key, transform in TRANSFORMS.items()
            }
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.execute(text(rules.DDL))
            c.execute(text(collection.DDL))
            c.execute(text(news_source.DDL))
            c.execute(text(absence.DDL))
            c.execute(text(news_queue.DDL))
            c.execute(text(news_cost.DDL))
            c.execute(text(news_execution.DDL))
            c.execute(text(news_reconcile.DDL))
            # Match existing migration ownership: temporary trigger-installer
            # grants only, removed before any restricted application checks.
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            for guard in ("guard_model_queue()", "guard_model_risk_reservation()"):
                c.exec_driver_sql(
                    f"GRANT EXECUTE ON FUNCTION gmi.{guard} TO gmi_schema_owner"
                )
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.execute(text(news_cost.TRIGGERS))
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            for guard in ("guard_model_queue()", "guard_model_risk_reservation()"):
                c.exec_driver_sql(
                    f"REVOKE EXECUTE ON FUNCTION gmi.{guard} FROM gmi_schema_owner"
                )
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            assert "news-[0-5]" in c.scalar(SOURCE_CONSTRAINT)
            assert "strategic-competition-plan-v7" in c.scalar(COLLECTION_CONSTRAINT)
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            for signature, definition in (
                (collection_handoff.REFERENCE_SIGNATURE, collection_handoff.REFERENCE),
                (collection_handoff.SIGNATURE, collection_handoff.HANDOFF),
                (phase_start.SIGNATURE, phase_start.INITIALIZE),
                (handoff.SIGNATURE, handoff.HANDOFF),
                (phase_resume.SIGNATURE, strategy_handoff.enter(phase_resume.ENTER)),
                (coverage.SIGNATURE, strategy_handoff.coverage(coverage.COVERAGE)),
                (model_phase.SIGNATURE, model_phase.REQUIRE),
                (source_phase.PHASE_SIGNATURE, source_phase.PHASE),
                (source_phase.BIND_SIGNATURE, source_phase.BIND),
            ):
                c.execute(text(definition))
                c.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
            for signature, definition in NEWS_HELPERS:
                c.execute(text(definition))
                c.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
            for signature, definition in definitions.items():
                owner = previous[signature][1]
                assert owner in {"gmi_schema_owner", "gmi_auth_function_owner"}
                c.exec_driver_sql(f"SET LOCAL ROLE {owner}")
                c.execute(text(definition))
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql(
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
            )
            c.exec_driver_sql("RESET ROLE")
            current = function_inventory(c)
            assert set(current) - set(previous) == {s for s, _ in NEWS_HELPERS} | {
                collection_handoff.REFERENCE_SIGNATURE,
                collection_handoff.SIGNATURE,
                phase_start.SIGNATURE,
                handoff.SIGNATURE,
                phase_resume.SIGNATURE,
                coverage.SIGNATURE,
                model_phase.SIGNATURE,
                source_phase.PHASE_SIGNATURE,
                source_phase.BIND_SIGNATURE,
            }
            for key, value in previous.items():
                assert current[key][1:] == value[1:]
                assert (current[key][0] != value[0]) == (key in TRANSFORMS)
            for signature in (
                collection_handoff.REFERENCE_SIGNATURE,
                collection_handoff.SIGNATURE,
                phase_start.SIGNATURE,
                handoff.SIGNATURE,
                phase_resume.SIGNATURE,
                coverage.SIGNATURE,
                model_phase.SIGNATURE,
                source_phase.PHASE_SIGNATURE,
                source_phase.BIND_SIGNATURE,
            ):
                assert "gmi_authenticated_runtime" not in current[signature][2]
            for signature, _ in NEWS_HELPERS:
                assert "gmi_authenticated_runtime" not in current[signature][2]
            for role in ("gmi_authenticated_runtime", "gmi_operator_runtime"):
                for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                    assert (
                        c.scalar(
                            text(
                                "SELECT has_table_privilege(:role,"
                                "'gmi.news_model_operations',:privilege)"
                            ),
                            dict(role=role, privilege=privilege),
                        )
                        is False
                    )
            assert c.execute(
                text(
                    "SELECT relrowsecurity,relforcerowsecurity FROM pg_class "
                    "WHERE oid='gmi.news_model_operations'::regclass"
                )
            ).one() == (True, True)
            passed.append(
                f"{len(TRANSFORMS)} replacements preserve ACLs; "
                f"{len(NEWS_HELPERS)} news helpers plus nine phase helpers ungranted"
            )
            passed.append(
                "C fees retain forced RLS and no runtime/operator table grant"
            )
            from tools.verification.c_runtime_interface_cases import (
                verify as runtime_interfaces,
            )

            passed.extend(runtime_interfaces(c))
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            from tools.verification.c_news_binding_cases import verify as binding_cases

            passed.extend(binding_cases(c))
            from tools.verification.c_news_model_queue_cases import prepare_controls

            prepare_controls(c)
            for profiles in profile_counts:
                cases = c_phase_start_cases.verify(
                    c,
                    proof,
                    root_fixture,
                    renewal_proof,
                    profiles=profiles,
                    histories=int(profiles == 4),
                    translate=translate,
                )
                passed.extend(f"profiles={profiles}: {case}" for case in cases)
        finally:
            tx.rollback()
        admit_artwork_catalog(c)
        assert function_inventory(c) == original and c.scalar(CONSTRAINT) == constraint
        assert c.scalar(COLLECTION_CONSTRAINT) == collection_constraint
        assert c.scalar(SOURCE_CONSTRAINT) == source_constraint
        assert c.scalar(HISTORY_CONSTRAINT) == history_constraint
        assert (
            c.execute(
                text(
                    "SELECT conname,pg_get_constraintdef(oid) FROM pg_constraint "
                    "WHERE connamespace='gmi'::regnamespace AND conname=ANY(:names) "
                    "ORDER BY conname"
                ),
                dict(names=list(RECOVERY_CONSTRAINTS)),
            ).all()
            == queue_constraints
        )
        passed.append(
            "exact SC42 functions and eleven constraints restored by rollback"
        )
    return dict(
        passed=passed,
        profiles_checked=profile_counts,
        translation_planned=translate,
        production_adoption=False,
        source_or_model_calls=0,
        fixture_scope="isolated role switches; synthetic root storage, not generation",
        not_verified=[
            "natural expiry and later-stage recovery",
            "runtime-role C publication and whole-worker completion",
            "original-only worker and later model continuation remain unintegrated",
            "live C source/model results, worker composition and successor migration",
        ],
    )
