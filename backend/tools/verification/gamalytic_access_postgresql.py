"""Networkless version-bound phase access on the composed progress fixture.

Actual lease/checkpoint/phase/coverage/authorization helpers run. Password and
fee admission remain explicit allow/deny stubs; B/model table projections are
minimal. This is not a full migration, worker resume, supplier or production test.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import product_job_claims as claims
from game_market_intel.storage.postgresql import product_job_commercial_access as access
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_model as model
from game_market_intel.storage.postgresql import product_job_phase_source as source
from game_market_intel.storage.postgresql import product_job_source as operation
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_handoff_postgresql import JOBS, SNAPSHOT, where
from tools.verification.gamalytic_input_postgresql import context
from tools.verification.gamalytic_progress_postgresql import verify as progress

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs

DEFINITIONS = (
    (
        coverage.SIGNATURE,
        access.coverage(dict(news.PHASE_HELPERS)[coverage.SIGNATURE]),
        "$job_phase_coverage$",
        False,
    ),
    (
        claims.AUTH_SIGNATURE,
        coverage.authorization(claims.AUTH),
        "$job_auth$",
        False,
    ),
    (model.SIGNATURE, access.model(model.REQUIRE), "$job_model_phase$", False),
    (source.PHASE_SIGNATURE, source.PHASE, "$job_source_phase$", False),
    (
        source.BIND_SIGNATURE,
        access.collection_binding(source.BIND),
        "$bind_job_collection$",
        True,
    ),
    (
        operation.SOURCE_SIGNATURE,
        access.source_operation(source.source(operation.SOURCE)),
        "$job_source$",
        True,
    ),
)
CONTEXT = (
    "app.current_user_id",
    "app.password_session_id",
    "app.password_credential_digest",
    "app.password_policy_version",
    "app.password_deadline",
)


def install(proof: Proof) -> None:
    proof.run(
        "access-fixture-projections",
        """ALTER TABLE gmi.model_executions ADD COLUMN kind text;
        CREATE TABLE gmi.model_queue(kind text,operation_id uuid);
        CREATE TABLE gmi.strategy_attempts(run_id uuid);
        GRANT SELECT ON gmi.model_queue,gmi.strategy_attempts TO gmi_auth_function_owner;
        GRANT INSERT ON gmi.daily_product_operations TO gmi_auth_function_owner;
        GRANT UPDATE ON gmi.users,gmi.daily_product_attempts TO gmi_auth_function_owner;""",
        role="postgres",
    )
    for signature, definition, _, _ in DEFINITIONS:
        proof.run(
            "install-access-helper",
            definition.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
            + f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            + f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;",
            role="postgres",
        )


def model_call(case: Inputs, kind: str) -> str:
    return (
        f"SELECT gmi.require_product_job_model_phase('{case.context.owner_user_id}',"
        f"'{case.context.attempt_id}','{kind}')"
    )


def source_call(case: Inputs, kind: str) -> str:
    return (
        f"SELECT gmi.require_product_job_source_phase(j,'{kind}') "
        f"FROM gmi.product_jobs j WHERE {where(case)}"
    )


def authorize(case: Inputs) -> str:
    names = "ARRAY[" + ",".join(f"'{name}'" for name in CONTEXT) + "]"
    return f"""SELECT jsonb_build_object(
        'state',gmi.product_job_authorization_state(j,true),
        'after',(SELECT jsonb_agg(current_setting(n,true) ORDER BY ordinal)
            FROM unnest({names}) WITH ORDINALITY v(n,ordinal)))
        FROM gmi.product_jobs j WHERE {where(case)}"""


class Observer:
    def __init__(self) -> None:
        self.observed: list[dict[str, Any]] = []

    def __call__(self, proof: Proof, case: Inputs) -> None:
        if not self.observed:
            install(proof)
        phase = case.checkpoint.current
        assert phase and case.authorization and case.attempt.execution_budget
        owner = case.context.owner_user_id.int
        before = (
            proof.run("access-jobs-before", JOBS, role="postgres"),
            proof.run("access-state-before", SNAPSHOT, role="postgres"),
        )
        covered = proof.run(
            "current-phase-coverage",
            context(case)
            + f"SELECT gmi.product_job_session_coverage_until(j,true) FROM gmi.product_jobs j WHERE {where(case)}",
            owner=owner,
        )
        assert datetime.fromisoformat(covered) == phase.deadline_at
        values = json.loads(
            proof.run(
                "current-phase-auth", context(case) + authorize(case), owner=owner
            )
        )
        assert values["state"] == "authorized"
        assert values["after"] == [
            str(case.context.owner_user_id),
            identity(400),
            "73" * 32,
            "synthetic",
            case.authorization.admission_deadline.isoformat(),
        ]
        for kind in ("research", "news", "strategy", "translation"):
            expected = (
                None if kind == phase.phase else "Product model phase is not current"
            )
            raw = proof.run(
                f"{phase.phase}-model-{kind}",
                context(case) + model_call(case, kind),
                owner=owner,
                error=expected,
            )
            if expected is None:
                assert raw == "t"
        matching_source = phase.phase in {"research", "competition_collection", "news"}
        raw = proof.run(
            f"{phase.phase}-source",
            context(case) + source_call(case, phase.phase),
            owner=owner,
            error=None
            if matching_source
            else "Product source phase receipt unavailable",
        )
        if matching_source:
            assert raw == "t"
        if case.attempt.original:
            # Old root operation cannot regain source dispatch after root handoff.
            proof.run(
                "stale-root-source-rejected",
                context(case)
                + f"SELECT gmi.require_product_job_source('{case.context.owner_user_id}','{identity(990)}','joint')",
                owner=owner,
                error="Product source phase is not current",
            )
        if phase.phase == "competition_collection":
            self.collection(proof, case)
        if phase.phase == "news":
            self.session_and_fence(proof, case)
            self.pair_and_context(proof, case)
        assert proof.run("access-jobs-after", JOBS, role="postgres") == before[0]
        assert proof.run("access-state-after", SNAPSHOT, role="postgres") == before[1]
        self.observed.append(
            dict(
                owner=str(case.context.owner_user_id),
                budget=case.attempt.execution_budget.version,
                phase=phase.phase,
                deadline=phase.deadline_at.isoformat(),
                coverage=covered,
                state_unchanged=True,
            )
        )

    @staticmethod
    def collection(proof: Proof, case: Inputs) -> None:
        owner = str(case.context.owner_user_id)
        request = str(case.context.attempt_id)
        bound = identity(950)
        # Test the real binding and source guard, then roll back only this
        # synthetic fixture so the existing downstream publication can proceed.
        proof.run(
            "B-source-binding-without-model-authority",
            context(case)
            + f"""DO $check$ BEGIN
            IF NOT gmi.bind_product_job_collection('{owner}','{request}',
                '{case.context.request_sha256}','{bound}',true)
                OR NOT gmi.bind_product_job_collection('{owner}','{request}',
                '{case.context.request_sha256}','{bound}',false)
                OR NOT gmi.require_product_job_source('{owner}','{bound}','report')
            THEN RAISE EXCEPTION 'B positive boundary failed'; END IF;
            RAISE EXCEPTION 'B fixture verified; rollback only';
            END; $check$""",
            owner=case.context.owner_user_id.int,
            error="B fixture verified; rollback only",
        )
        proof.run(
            "B-model-activity-rejected",
            f"INSERT INTO gmi.model_queue VALUES('strategy','{bound}');"
            "SET LOCAL ROLE gmi_auth_function_owner;"
            f"SET LOCAL app.current_user_id='{owner}';"
            + context(case)
            + f"SELECT gmi.bind_product_job_collection('{owner}','{request}',"
            f"'{case.context.request_sha256}','{bound}',true)",
            role="postgres",
            error="Collection operation has model activity",
        )

    @staticmethod
    def pair_and_context(proof: Proof, case: Inputs) -> None:
        owner = case.context.owner_user_id.int
        other = (
            "product-job-quote-v2"
            if case.quote.version == "product-job-quote-v3"
            else "product-job-quote-v3"
        )
        for version, expected in (
            (other, "Session coverage frozen policy differs"),
            ("unsupported", "Session coverage quote binding differs"),
        ):
            proof.run(
                "coverage-version-pair-rejected",
                context(case)
                + f"""DO $pair$ DECLARE j gmi.product_jobs; q jsonb; BEGIN
                SELECT * INTO j FROM gmi.product_jobs WHERE {where(case)};
                q:=convert_from(j.quote_content,'UTF8')::jsonb;
                q:=jsonb_set(q,'{{version}}',to_jsonb('{version}'::text));
                j.quote_content:=convert_to(q::text,'UTF8');
                j.quote_sha256:=encode(sha256(j.quote_content),'hex');
                PERFORM gmi.product_job_session_coverage_until(j,true);
                END; $pair$""",
                owner=owner,
                error=expected,
            )
        names = "ARRAY[" + ",".join(f"'{name}'" for name in CONTEXT) + "]"
        for outcome, guard in (("authorized", "allow"), ("authentication", "deny")):
            proof.run(
                "authorization-restores-distinct-caller-context",
                context(case)
                + f"""SET LOCAL test.authentication='{guard}';
                DO $context$ DECLARE j gmi.product_jobs; names text[]:={names};
                    idx integer; observed text; BEGIN
                SELECT * INTO j FROM gmi.product_jobs WHERE {where(case)};
                FOR idx IN 1..array_length(names,1) LOOP
                    PERFORM set_config(names[idx],'caller-context-'||idx::text,true);
                END LOOP;
                observed:=gmi.product_job_authorization_state(j,true);
                IF observed IS DISTINCT FROM '{outcome}'
                THEN RAISE EXCEPTION 'Authorization outcome differs'; END IF;
                FOR idx IN 1..array_length(names,1) LOOP
                    IF current_setting(names[idx],true) IS DISTINCT FROM 'caller-context-'||idx::text
                    THEN RAISE EXCEPTION 'Authorization leaked caller context'; END IF;
                END LOOP;
                END; $context$""",
                owner=owner,
            )

    @staticmethod
    def session_and_fence(proof: Proof, case: Inputs) -> None:
        assert case.checkpoint.current
        owner = case.context.owner_user_id.int
        for label, mutation, error in (
            (
                "worker",
                f"SET LOCAL app.product_job_worker='{identity(501)}';",
                "Product job execution lease unavailable",
            ),
            (
                "fence",
                "SET LOCAL app.product_job_fence='2';",
                "Product job execution lease unavailable",
            ),
            (
                "credential",
                f"SET LOCAL app.password_credential_digest='{'74' * 32}';",
                "Product job execution lease unavailable",
            ),
            (
                "permission",
                "SET LOCAL test.authentication='deny';",
                "Product execution authentication unavailable",
            ),
            (
                "fees",
                "SET LOCAL test.fees='deny';",
                "Product execution context unavailable",
            ),
        ):
            proof.run(
                label + "-model-rejected",
                context(case) + mutation + model_call(case, "news"),
                owner=owner,
                error=error,
            )
        # Shorten only the synthetic session within a failed transaction. Phase,
        # product and accepted authorization clocks must not be renewed.
        short = (
            f"UPDATE gmi.application_sessions SET idle_expires_at="
            f"'{case.checkpoint.current.deadline_at.isoformat()}'::timestamptz-interval '1 second' "
            f"WHERE user_id='{case.context.owner_user_id}';"
            "SET LOCAL ROLE gmi_auth_function_owner;"
            f"SET LOCAL app.current_user_id='{case.context.owner_user_id}';"
            + context(case)
        )
        proof.run(
            "short-session-model-rejected",
            short + model_call(case, "news"),
            role="postgres",
            error="Product model phase session coverage unavailable",
        )
        proof.run(
            "short-session-source-rejected",
            short + source_call(case, "news"),
            role="postgres",
            error="Product source phase session coverage unavailable",
        )
        proof.run(
            "runtime-phase-not-granted",
            context(case) + model_call(case, "news"),
            owner=owner,
            role="gmi_authenticated_runtime",
            error="permission denied for function require_product_job_model_phase",
        )


def independent(proof: Proof) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for signature, definition, tag, definer in DEFINITIONS:
        observed = json.loads(
            proof.run(
                "independent-access-catalog",
                f"""SELECT jsonb_build_object('body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
                'owner',pg_get_userbyid(proowner),'definer',prosecdef,
                'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
                FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure""",
                role="postgres",
            )
        )
        assert observed == dict(
            body_sha256=sha256(definition.split(tag)[1].encode()).hexdigest(),
            owner="gmi_auth_function_owner",
            definer=definer,
            runtime_execute=False,
            public_execute=False,
        )
        result[signature] = observed
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    observer = Observer()
    try:
        result = progress(proof, observe=observer)
        assert len(observer.observed) == 7
        result.update(
            access_catalog=independent(proof),
            access_observations=observer.observed,
            scope=__doc__,
        )
    except Exception as error:
        args.output.write_text(
            json.dumps(
                dict(
                    status="failed",
                    error_type=type(error).__name__,
                    error=str(error),
                    calls=proof.calls,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps({**result, "calls": proof.calls}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
