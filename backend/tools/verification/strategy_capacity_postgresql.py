"""Installed capacity/legacy parity and refusals using read-only synthetic input."""

import json
from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from sqlalchemy import text

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_capacity import (
    C_SAVED_BYTES,
)
from tests.unit.test_automatic_research_planning import context
from tests.unit.test_continuing_research_policy import compile_at
from tests.unit.test_strategy_capacity_automatic import expanded_policy
from tools.verification.language_routing_postgresql import rejected
from tools.verification.strategy_fixtures import originals

MODEL = text("SELECT gmi.validate_automatic_strategy(:owner,CAST(:p AS jsonb))")
POLICY = text("SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))")
COLLECTION = text("SELECT gmi.validate_competition_plan(CAST(:p AS jsonb))")
DERIVE = text("SELECT gmi.automatic_strategy_plan(:owner,CAST(:p AS jsonb),:stamp)")


def verify(admin):
    passed = []
    now = datetime.now(UTC)
    for owner in (1, 2, 100001):
        for languages in (False, True):
            policy = expanded_policy(language=languages, ongoing=True)
            legacy_data = policy.model_dump()
            legacy_data["strategy_cost"].update(
                version="strategic-core-synthetic-v1", request_bytes=1048576
            )
            legacy = type(policy).model_validate(legacy_data)
            current = compile_at(policy, now, owner)
            old = compile_at(legacy, now, owner)
            raw = originals(now)[0]
            original = JointReportExport.model_validate_json(raw)
            binding = bind_target_collection(
                current,
                context(owner),
                policy,
                report_id=original.report.report_id,
                original_sha256=sha256(raw).hexdigest(),
                original_bytes=raw,
                now=now,
            )
            assert binding.plan is not None
            with admin.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                for admitted_policy, execution in ((policy, current), (legacy, old)):
                    connection.execute(
                        POLICY, {"p": admitted_policy.model_dump_json()}
                    ).all()
                    observed = connection.scalar(
                        DERIVE,
                        dict(
                            owner=UUID(int=owner),
                            p=admitted_policy.model_dump_json(),
                            stamp=now,
                        ),
                    )
                    assert observed == execution.model_plan.model_dump(mode="json")
                    connection.execute(
                        MODEL,
                        dict(owner=UUID(int=owner), p=json.dumps(observed)),
                    ).all()
                connection.execute(
                    COLLECTION, {"p": binding.plan.model_dump_json()}
                ).all()
                model = current.model_plan.model_dump(mode="json")
                for key, value in (
                    ("version", "strategic-plan-v3"),
                    ("synthesis_input_bytes", 262144),
                    ("review_input_bytes", 524288),
                    ("model_calls", 3),
                    ("owner_user_id", str(UUID(int=owner + 1))),
                ):
                    altered = deepcopy(model)
                    altered[key] = value
                    rejected(
                        connection,
                        MODEL,
                        dict(owner=UUID(int=owner), p=json.dumps(altered)),
                        "Strategic configuration unavailable",
                    )
                for key in ("request_bytes", "extraction_output", "synthesis_output"):
                    altered = deepcopy(model)
                    altered["cost"][key] += 1
                    rejected(
                        connection,
                        MODEL,
                        dict(owner=UUID(int=owner), p=json.dumps(altered)),
                        "Strategic configuration unavailable",
                    )
                altered = binding.plan.model_dump(mode="json")
                altered["version"] = "strategic-competition-plan-v6"
                rejected(
                    connection,
                    COLLECTION,
                    {"p": json.dumps(altered)},
                    "Competitive model timing version differs",
                )
                altered = policy.model_dump(mode="json")
                altered["news"]["cost"] = altered["strategy_cost"]
                rejected(
                    connection,
                    POLICY,
                    {"p": json.dumps(altered)},
                    "Expanded strategy requires its commercial policy",
                )
                constraint = connection.scalar(
                    text(
                        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                        "WHERE conrelid='gmi.strategy_artifacts'::regclass "
                        "AND conname='strategy_artifacts_content_check'"
                    )
                )
                assert str(C_SAVED_BYTES) in constraint
                assert current.reserved_usd_nano == old.reserved_usd_nano
                assert current.model_calls == old.model_calls
                assert current.deadline_at == old.deadline_at
                connection.rollback()
            passed.append(
                f"owner={owner}/language={languages}: installed v4 and legacy parity; "
                "10 altered plans/costs refused, original fees/calls/clock preserved"
            )
    return passed
