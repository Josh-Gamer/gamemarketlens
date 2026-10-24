"""Inactive C atomic start verification on an admitted, isolated SC42 predecessor."""

from sqlalchemy import text

from game_market_intel.storage.postgresql import news_model_execution as news_execution
from game_market_intel.storage.postgresql import news_model_queue as news_queue
from game_market_intel.storage.postgresql import (
    news_model_reconciliation as news_reconcile,
)
from game_market_intel.storage.postgresql import (
    product_job_collection_handoff as collection_handoff,
)
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_handoff as handoff
from game_market_intel.storage.postgresql import product_job_phase_model as model_phase
from game_market_intel.storage.postgresql import (
    product_job_phase_resume as phase_resume,
)
from game_market_intel.storage.postgresql import (
    product_job_phase_source as source_phase,
)
from game_market_intel.storage.postgresql import product_job_phase_start as phase_start
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from game_market_intel.storage.postgresql.news_product_definitions import (
    NEWS_HELPERS,
    TRANSFORMS,
)
from game_market_intel.storage.postgresql.news_product_foundation import (
    install as install_foundation,
)
from game_market_intel.storage.postgresql.news_product_install import install_phases
from tools.verification import c_phase_start_cases
from tools.verification.product_jobs_pg import function_inventory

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
            install_phases(c)
            assert "news-[0-5]" in c.scalar(SOURCE_CONSTRAINT)
            assert "strategic-competition-plan-v7" in c.scalar(COLLECTION_CONSTRAINT)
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
            "original-only and later continuation through a native whole worker",
            "live C source/model, application admission and committed migration",
        ],
    )
