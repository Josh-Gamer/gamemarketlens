"""Installed SC46 language/legacy derivation parity; no row or provider writes."""

import json
from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.language_plan_rules import (
    profile_query_suffix,
)
from tests.unit.test_automatic_gamalytic_comparisons import READY, case
from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
from tests.unit.test_automatic_research_planning import context, originals
from tests.unit.test_continuing_research_policy import compile_at
from tools.verification.gamalytic_comparison_postgresql import document, operations

DERIVE = text(
    "SELECT gmi.derive_automatic_gamalytic_comparisons("
    "CAST(:input AS jsonb),CAST(:checkpoint AS jsonb),:operation,"
    "CAST(:operations AS jsonb),:stamp)"
)


def rejected(connection, statement, parameters, reason):
    with connection.begin_nested() as transaction:
        try:
            connection.execute(statement, parameters).all()
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            assert reason in str(error.orig)
        else:
            raise AssertionError("Changed language custody accepted.")
        finally:
            transaction.rollback()


def verify(admin):
    passed = []
    for profile in (
        None,
        "igdb-language-profile-request-v1",
        "igdb-language-profile-request-v2",
    ):
        languages = profile is not None
        play = profile == "igdb-language-profile-request-v2"
        for countries in (False, True):
            fixture = case(
                languages=languages,
                play=play,
                detail_contract=(
                    "gamalytic-detail-v2" if countries else "gamalytic-detail-v1"
                ),
            )
            source = fixture.source
            assert source.candidate and source.candidate.plan
            plan = source.candidate.plan
            expected = GamalyticPhaseBinding.bind(
                source.execution, fixture.bind()
            ).model_dump(mode="json")
            inputs = document(fixture)
            # Saved derivation uses its original logical clock. Current admission
            # needs a separate continuing policy and a fresh finite execution.
            policy_values = gamalytic_policy(ongoing=True).model_dump()
            policy_values["gamalytic"]["detail_contract"] = (
                source.execution.policy.gamalytic.detail_contract
            )
            if profile is not None:
                policy_values["language_profile"] = profile
            admission_policy = UniformResearchPolicy.model_validate(policy_values)
            now = datetime.now(UTC)
            current = compile_at(admission_policy, now)
            original = originals(now)[0]
            current_binding = bind_target_collection(
                current,
                context(),
                admission_policy,
                report_id=source.attempt.original.report_id,
                original_sha256=sha256(original).hexdigest(),
                original_bytes=original,
                now=now,
            )
            assert current_binding.plan
            parameters = dict(
                input=json.dumps(inputs),
                checkpoint=fixture.checkpoint.model_dump_json(),
                operation=expected["preview"]["operation_id"],
                operations=json.dumps(operations(expected)),
                stamp=READY,
            )
            with admin.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                connection.execute(
                    text(
                        "SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))"
                    ),
                    {"p": admission_policy.model_dump_json()},
                ).all()
                connection.execute(
                    text("SELECT gmi.validate_competition_plan(CAST(:p AS jsonb))"),
                    {"p": current_binding.plan.model_dump_json()},
                ).all()
                assert source.execution.policy.expires_at < now
                rejected(
                    connection,
                    text(
                        "SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))"
                    ),
                    {"p": source.execution.policy.model_dump_json()},
                    "Uniform research policy window unavailable",
                )
                assert expected == connection.scalar(DERIVE, parameters)
                query = connection.scalar(
                    text(
                        "WITH bound(plan) AS (VALUES(CAST(:p AS jsonb))) "
                        "SELECT 'where id = '||(plan#>>'{profiles,0,igdb_id}')||"
                        + profile_query_suffix()
                        + " FROM bound"
                    ),
                    {"p": plan.model_dump_json()},
                )
                assert query == plan.profile_query(plan.profiles[0].igdb_id)
                changed = deepcopy(inputs)
                rows = changed["collection"]["collection_receipts"]
                rows[0]["call"]["request_sha256"] = "0" * 64
                rejected(
                    connection,
                    DERIVE,
                    {**parameters, "input": json.dumps(changed)},
                    "Commercial comparison query journal differs",
                )
                if languages:
                    changed_policy = admission_policy.model_dump(mode="json")
                    changed_policy["language_profile"] = None
                    rejected(
                        connection,
                        text(
                            "SELECT gmi.validate_uniform_research_policy("
                            "CAST(:p AS jsonb))"
                        ),
                        {"p": json.dumps(changed_policy)},
                        "Uniform language profile selection unavailable",
                    )
                connection.rollback()
            passed.append(
                f"installed profile={profile}/countries={countries} "
                "policy, plan, exact query and comparison parity; tamper refused"
            )
    return passed
