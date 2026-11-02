"""Networkless mixed input proof over typed parents and actual source ledgers.

Real current lease, phase, policy/binding, Steam custody and webpage money/chain
guards run. Original-report admission, login issuance and full checkpoint
validation are synthetic fixture boundaries. No model reservation or dispatch,
full worker/publication, real provider or production acceptance is claimed.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

from game_market_intel.daily_product_usage import DailyUsage
from game_market_intel.research_reports.event_model_input import (
    prepare_event_model_input,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_allowance import WebAllowancePolicy
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
    WebPagePermission,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_projection import (
    WebSearchSnapshot,
    project_web_extract,
    project_web_search,
)
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.storage.postgresql import (
    commercial_product_compatibility as compatibility,
)
from game_market_intel.storage.postgresql import (
    commercial_product_definitions as commercial,
)
from game_market_intel.storage.postgresql import event_model_records as sql
from game_market_intel.storage.postgresql import event_model_steam as steam_sql
from game_market_intel.storage.postgresql import news_absence_publication as absence
from game_market_intel.storage.postgresql import news_collection_schema as journal_sql
from game_market_intel.storage.postgresql import (
    news_projection_publication as projections,
)
from game_market_intel.storage.postgresql import official_web_model_records as web_sql
from game_market_intel.storage.postgresql import official_web_phase_access as access
from game_market_intel.storage.postgresql import (
    official_web_product_guard as source_guard,
)
from game_market_intel.storage.postgresql import official_web_resume as resume
from game_market_intel.storage.postgresql import product_job_phase_model as model
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tests.unit.test_automatic_official_web_search import prepare
from tests.unit.test_event_model_input import steam
from tests.unit.test_owned_official_web import Probe
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded
from tools.verification.official_web_allowance_postgresql import configured
from tools.verification.official_web_collection_postgresql import byte_sql
from tools.verification.official_web_completion_postgresql import context, seed_job
from tools.verification.official_web_model_records_postgresql import (
    Fixture as WebFixture,
)
from tools.verification.official_web_money_recovery_postgresql import readback
from tools.verification.official_web_registration_postgresql import fixture
from tools.verification.official_web_registration_postgresql import (
    install as parent_install,
)

# Fixed synthetic fixture SQL, not production credentials or user-selected code.
# ruff: noqa: E501


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (
            model.SIGNATURE,
            access.model(commercial.TRANSFORMS[model.SIGNATURE](model.REQUIRE)),
        ),
        (
            absence.KNOWN_SIGNATURE,
            steam_sql.binding(compatibility.news_binding(absence.KNOWN)),
        ),
        (steam_sql.SIGNATURE, steam_sql.READ),
        (source_guard.SIGNATURE, source_guard.VALIDATE),
        (resume.READY_SIGNATURE, resume.READY),
        (web_sql.SIGNATURE, web_sql.READ),
        (sql.SIGNATURE, sql.READ),
    )


def install(proof: Proof) -> None:
    parent_install(proof)
    proof.run(
        "install-real-input-guards-and-explicit-synthetic-parent-gaps",
        """
DROP TABLE gmi.news_collection_runs;
CREATE TABLE gmi.automatic_reports(owner_user_id uuid,report_id text,PRIMARY KEY(owner_user_id,report_id));
CREATE FUNCTION gmi.require_running_news_binding(uuid,uuid,uuid,bytea) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Running model operation intentionally outside this fresh-input fixture.'; END $$;
REVOKE ALL ON FUNCTION gmi.require_running_news_binding(uuid,uuid,uuid,bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.require_running_news_binding(uuid,uuid,uuid,bytea) TO gmi_auth_function_owner;
"""
        + journal_sql.DDL
        + projections.DDL
        + "GRANT SELECT ON gmi.news_collection_runs,gmi.news_collection_events TO gmi_auth_function_owner;"
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in definitions()
        ),
        role="postgres",
    )


class Fixture(WebFixture):
    def __init__(self, proof: Proof) -> None:
        from decimal import Decimal

        self.proof, self.number, self.revision = proof, 1, 1
        self.records = []
        now = datetime.now(UTC)
        allowance = WebAllowancePolicy(
            revision=1,
            enabled=True,
            account_sha256="4" * 64,
            authority_sha256="e" * 64,
            period_starts_at=now - timedelta(hours=1),
            period_ends_at=now + timedelta(hours=1),
            verified_at=now,
            allocated_credits=Decimal(2),
            request_limit=2,
        )
        configured(proof, allowance)
        self.sample = fixture(allowance)
        self.probe = Probe(self.sample)
        self.captured, quote, cp, worker = self.sample
        self.steam, self.projections = steam(self.probe)
        assert not self.projections
        binding = prepare(self.sample).binding
        assert binding is not None
        self.journal = OfficialWebCollectionRecord(
            binding=binding, revision=1, state="reserved", updated_at=binding.created_at
        )
        self.attempt = self.captured.attempt
        current, execution = self.attempt, self.captured.execution
        usage = DailyUsage.from_attempts(
            current.owner_user_id, current.window, (current,)
        )
        owner, attempt = str(current.owner_user_id), str(current.attempt_id)
        pbytes, ebytes, before = (
            byte_sql(canonical(v)) for v in (execution.policy, execution, current)
        )
        raw_input = {
            "execution": canonical(execution).hex(),
            "attempt": current.model_dump(mode="json"),
            "original": self.captured.original_bytes.hex(),
            "target": canonical(self.captured.target).hex(),
            "run_id": str(self.captured.run_id),
            "candidate": None,
            "prior_receipts": None,
            "discovery": None,
            "collection": None,
            "bundle": None,
        }
        proof.run(
            "seed-typed-parents",
            f"INSERT INTO gmi.automatic_research_plans(owner_user_id,attempt_id,content,sha256,plan,request_sha256,policy_revision)"
            f" VALUES('{owner}','{attempt}',{ebytes},'{execution.sha256}',convert_from({ebytes},'UTF8')::jsonb,'{current.request_sha256}',1);"
            f"INSERT INTO gmi.uniform_research_policies VALUES(1,'{execution.policy.sha256}',{pbytes},convert_from({pbytes},'UTF8')::jsonb);"
            "INSERT INTO gmi.uniform_research_control VALUES(1,1,true);"
            f"INSERT INTO gmi.daily_product_days VALUES('{owner}','{current.window.day}',convert_from({byte_sql(canonical(usage))},'UTF8')::jsonb);"
            f"INSERT INTO gmi.daily_product_attempts VALUES('{owner}','{attempt}','{current.window.day}',1,convert_from({before},'UTF8')::jsonb,'{current.created_at.isoformat()}','{current.created_at.isoformat()}');"
            f"INSERT INTO gmi.daily_product_events VALUES('{owner}','{attempt}',1,'reserve',convert_from({before},'UTF8')::jsonb,'{current.created_at.isoformat()}');"
            f"INSERT INTO gmi.synthetic_web_input VALUES('{owner}',convert_from({byte_sql(encoded(raw_input).encode())},'UTF8')::jsonb);"
            f"INSERT INTO gmi.automatic_reports VALUES('{owner}','{self.steam.report_id}');",
            role="postgres",
        )
        seed_job(proof, self.journal)
        proof.run(
            "seed-exact-original-checkpoint",
            f"UPDATE gmi.product_jobs SET execution_checkpoint_content={byte_sql(canonical(cp))},"
            f"execution_checkpoint_sha256='{fingerprint(cp.model_dump(mode='json'))}',"
            f"execution_deadline='{worker.authorization.deadline.isoformat()}',"
            f"execution_seconds=EXTRACT(EPOCH FROM ('{worker.authorization.deadline.isoformat()}'::timestamptz-execution_started_at))::integer,"
            f"session_deadline='{worker.authorization.admission_deadline.isoformat()}' WHERE owner_user_id='{owner}';",
            role="postgres",
        )
        j = self.steam
        assert j.closed_at is not None
        receipts = json.dumps(
            [r.model_dump(mode="json") for r in j.collection_receipts],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        proof.run(
            "seed-typed-known-steam-absence",
            f"INSERT INTO gmi.news_collection_runs(run_id,owner_user_id,attempt_id,request_sha256,report_id,"
            "original_sha256,execution_sha256,binding_content,binding_sha256,binding,collection_receipts,state,revision,"
            "session_id,credential_digest,session_policy,created_at,updated_at,source_deadline_at,closed_at)"
            f" VALUES('{j.run_id}','{owner}','{attempt}','{j.request_sha256}','{j.report_id}','{j.original_sha256}',"
            f"'{j.execution_sha256}',{byte_sql(canonical(j.binding))},'{j.binding_sha256}',"
            f"convert_from({byte_sql(canonical(j.binding))},'UTF8')::jsonb,"
            f"convert_from({byte_sql(receipts)},'UTF8')::jsonb,'known',{j.revision},"
            f"'{worker.authorization.session}',decode(repeat('a',64),'hex'),'synthetic-original-proof',"
            f"'{j.created_at.isoformat()}','{j.updated_at.isoformat()}','{j.source_deadline_at.isoformat()}','{j.closed_at.isoformat()}');",
            role="postgres",
        )
        self.bound = (
            context(self.journal)
            + f"SET LOCAL app.password_deadline='{worker.authorization.admission_deadline.isoformat()}';"
        )

    def advance(self, record: OfficialWebCollectionRecord, action: str) -> None:
        from tools.verification.official_web_collection_postgresql import parse
        from tools.verification.official_web_product_postgresql import statement

        query, after = statement(self.attempt, self.revision, record, action)
        result = self.proof.run(
            f"owner{self.number}-{action}", self.bound + query, owner=self.number
        )
        assert parse(result) == record
        self.attempt, self.journal, self.revision = after, record, self.revision + 1

    def settle(self) -> None:
        from game_market_intel.research_reports.official_web_accounting import (
            WebMoneyEvidence,
        )
        from tools.verification.official_web_money_recovery_postgresql import (
            retain_sql,
        )

        stamp = datetime.now(UTC)
        evidence = WebMoneyEvidence(
            binding_sha256=self.journal.binding.sha256,
            evidence_sha256="e" * 64,
            actual_usd_nano=7,
            verified_at=stamp,
        )
        self.proof.run(
            "retain-verified-money",
            self.bound + retain_sql(self.journal, evidence),
            owner=self.number,
        )
        self.advance(self.journal.verify_money(evidence, stamp), "money")

    def collect(self) -> None:
        """Each committed source step carries the original worker proof."""
        self.advance(self.journal, "register")
        self.advance(self.journal.dispatch(datetime.now(UTC)), "dispatch")
        request = self.journal.binding.request
        assert isinstance(request, OfficialWebSearch)
        body = encoded(
            dict(
                query=request.query,
                results=[
                    dict(
                        url="https://studio.example.com/update",
                        title="Synthetic update",
                    ),
                    dict(
                        url="https://studio.example.com/failed",
                        title="Unavailable page",
                    ),
                ],
            )
        ).encode()
        self.observed(body)
        snapshot = project_web_search(body, request, datetime.now(UTC))
        self.advance(self.journal.project(snapshot, datetime.now(UTC)), "project")
        self.settle()
        self.records.append(self.journal)
        assert isinstance(snapshot, WebSearchSnapshot)
        extracted = snapshot.extraction((0, 1))
        assert self.captured.execution.policy.official_web is not None
        web = self.captured.execution.policy.official_web
        deadline = self.journal.binding.created_at + timedelta(seconds=240)
        assert web.page_permission is not None
        binding = OfficialWebCollectionBinding.model_validate(
            {
                **self.journal.binding.model_dump(),
                "operation_id": uuid5(
                    self.attempt.attempt_id,
                    "official-web:extract:" + self.captured.execution.sha256,
                ),
                "request": extracted,
                "supplier_quote": web.extract_quote,
                "provider_permission": web.provider_permission.for_execution(deadline),
                "deadline_at": deadline,
                "page_permissions": tuple(
                    WebPagePermission(
                        url=p.url,
                        permission=web.page_permission.for_execution(deadline),
                    )
                    for p in extracted.pages
                ),
            }
        )
        self.advance(
            OfficialWebCollectionRecord(
                binding=binding,
                revision=1,
                state="reserved",
                updated_at=binding.created_at,
            ),
            "register",
        )
        self.advance(self.journal.dispatch(datetime.now(UTC)), "dispatch")
        body = encoded(
            dict(
                results=[
                    dict(
                        url=extracted.pages[0].url,
                        raw_content="本次更新包含新关卡。An explicitly retained update.",
                    )
                ],
                failed_results=[
                    dict(url=extracted.pages[1].url, error="Synthetic unavailable")
                ],
            )
        ).encode()
        self.observed(body)
        projected = project_web_extract(body, extracted, datetime.now(UTC))
        self.advance(self.journal.project(projected, datetime.now(UTC)), "project")
        self.settle()
        self.records.append(self.journal)

    def query(self, seconds: int = 300) -> str:
        return self.bound + (
            "SELECT encode(gmi.read_event_model_input_internal("
            f"'{self.attempt.owner_user_id}','{self.attempt.attempt_id}',{seconds}),'hex')"
        )

    def expected(self) -> dict[str, Any]:
        value = prepare_event_model_input(
            self.captured,
            self.probe.worker.product,
            self.captured.execution.policy,
            self.probe.quote,
            self.probe.checkpoint,
            self.probe.worker,
            self.steam,
            self.projections,
            self.records[0],
            self.records[1],
            now=datetime.now(UTC),
        )
        value.require_model_wait(datetime.now(UTC))
        return {
            "scope": value.scope.model_dump(mode="json"),
            "records": [r.model_dump(mode="json") for r in value.records],
            "cost": value.cost.model_dump(mode="json"),
            "authorization_reference": value.authorization_reference,
        }


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    f = Fixture(proof)
    proof.run(
        "missing-expected-web-is-not-absence",
        f.query(),
        owner=1,
        error="expected source inventory",
    )
    f.collect()
    before = readback(proof, "accounting-before-mixed-input")
    expected = f.expected()
    for seconds in (300, 630):
        actual = json.loads(
            bytes.fromhex(
                proof.run(f"web-only-input-{seconds}", f.query(seconds), owner=1)
            )
        )
        assert actual == expected
        assert len(actual["records"]) == 1
    verify_hash_representations(proof, f, expected)
    assert readback(proof, "input-preserves-accounting-and-credit-holds") == before
    proof.run("wrong-owner", f.query(), owner=2, error="Mixed event model authority")
    proof.run(
        "runtime-has-no-internal-grant",
        f.query(),
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function",
    )
    proof.run(
        "unknown-wait-budget",
        f.query(301),
        owner=1,
        error="Mixed event model authority",
    )
    proof.run(
        "running-needs-a-real-operation",
        f.query(0),
        owner=1,
        error="intentionally outside",
    )
    return verify_remaining(proof, f, before, expected)


def verify_hash_representations(
    proof: Proof, f: Fixture, expected: dict[str, Any]
) -> None:
    """Equivalent stored values agree; changed instants remain distinct."""
    assert f.steam.collection_receipts
    native_times = """
UPDATE gmi.news_collection_runs n SET collection_receipts=(
    SELECT jsonb_agg(r||jsonb_build_object('updated_at',
        (r->>'updated_at')::timestamptz) ORDER BY ord)
    FROM jsonb_array_elements(n.collection_receipts) WITH ORDINALITY receipts(r,ord));
"""
    shifted_time = """
UPDATE gmi.news_collection_runs SET collection_receipts=jsonb_set(
    collection_receipts,'{0,updated_at}',to_jsonb(
        (collection_receipts#>>'{0,updated_at}')::timestamptz-interval '1 microsecond'));
"""
    optional_reference = """
WITH original AS(
 SELECT request_id,convert_from(execution_checkpoint_content,'UTF8')::jsonb AS value
 FROM gmi.product_jobs
), projected AS(
 SELECT request_id,gmi.news_binding_canonical(value||jsonb_build_object('completed',(
  SELECT jsonb_agg(item||jsonb_build_object('reference',
   CASE WHEN item#>'{reference,operation_id}'='null'::jsonb
    THEN (item->'reference')-'operation_id' ELSE item->'reference' END) ORDER BY ord)
  FROM jsonb_array_elements(value->'completed') WITH ORDINALITY completed(item,ord))),0) AS content
 FROM original
)
UPDATE gmi.product_jobs j SET execution_checkpoint_content=p.content,
 execution_checkpoint_sha256=encode(sha256(p.content),'hex')
 FROM projected p WHERE j.request_id=p.request_id;
"""
    for label, change, same in (
        ("native-receipt-offset-is-equivalent", native_times, True),
        ("receipt-microsecond-remains-bound", native_times + shifted_time, False),
        ("absent-optional-operation-is-null", optional_reference, True),
    ):
        actual = json.loads(
            bytes.fromhex(
                proof.run(
                    label,
                    "SAVEPOINT receipt_encoding;"
                    + change
                    + f.query()
                    + "; ROLLBACK TO SAVEPOINT receipt_encoding",
                    owner=1,
                    role="postgres",
                )
            )
        )
        if same:
            assert actual == expected
        else:
            assert (
                actual["scope"]["news_collection_sha256"]
                != expected["scope"]["news_collection_sha256"]
            )
            actual["scope"]["news_collection_sha256"] = expected["scope"][
                "news_collection_sha256"
            ]
            assert actual == expected


def verify_remaining(
    proof: Proof, f: Fixture, before: Any, expected: dict[str, Any]
) -> dict[str, Any]:
    """Allow an interrupted read-only tail to reuse its committed source fixture."""
    mutations = (
        (
            "policy-revoked",
            "UPDATE gmi.uniform_research_control SET enabled=false;",
            "parent or policy",
        ),
        (
            "request-changed",
            "UPDATE gmi.automatic_research_plans SET request_sha256=repeat('b',64);",
            "parent or policy",
        ),
        (
            "lease-lost",
            "UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second';",
            "lease",
        ),
        ("fence-lost", "UPDATE gmi.product_jobs SET fence=fence+1;", "lease"),
        (
            "checkpoint-seal-changed",
            "UPDATE gmi.product_jobs SET execution_checkpoint_sha256=repeat('b',64);",
            "product_job_checkpoint_bytes",
        ),
        (
            "steam-no-longer-known",
            "UPDATE gmi.news_collection_runs SET state='failed';",
            "known source custody",
        ),
        (
            "steam-receipt-without-outcome",
            "UPDATE gmi.news_collection_runs SET collection_receipts='[{}]';",
            "News model source receipt unavailable.",
        ),
        (
            "steam-unexpected-projection",
            "INSERT INTO gmi.news_collection_projections SELECT owner_user_id,run_id,0,'{}'::bytea,encode(sha256('{}'::bytea),'hex'),repeat('a',64),created_at FROM gmi.news_collection_runs;",
            "projection inventory",
        ),
        (
            "phase-wrong-version",
            """UPDATE gmi.product_jobs j SET execution_checkpoint_content=n.content,
            execution_checkpoint_sha256=encode(sha256(n.content),'hex')
            FROM (SELECT request_id,gmi.news_binding_canonical(
                convert_from(execution_checkpoint_content,'UTF8')::jsonb
                ||'{"version":"product-job-checkpoint-v2"}'::jsonb,0) AS content
                FROM gmi.product_jobs) n WHERE j.request_id=n.request_id;""",
            "original phase budget",
        ),
    )
    for label, mutation, error in mutations:
        proof.run(label, mutation + f.query(), owner=1, role="postgres", error=error)
    for flag, value, error in (
        ("app.synthetic_revoked", "true", "authentication"),
        ("app.product_job_worker", str(UUID(int=9999)), "lease"),
    ):
        bound_query = f.query().replace(
            "SELECT encode(", f"SET LOCAL {flag}='{value}'; SELECT encode(", 1
        )
        proof.run(flag, bound_query, owner=1, error=error)
    assert readback(proof, "all-negative-cases-preserve-fees") == before
    # SQL definitions and the exact input hashes are independently archived.
    for signature, _ in definitions():
        proof.run(
            "definition-" + signature.split("(")[0],
            f"SELECT pg_get_functiondef('gmi.{signature}'::regprocedure)",
            role="postgres",
        )
    return {
        "passed": True,
        "web_records": 1,
        "steam_records": 0,
        "failed_web_pages": 1,
        "scope_sha256": fingerprint(expected["scope"]),
        "records_sha256": fingerprint(expected["records"]),
        "accounting_unchanged": True,
        "unknown_supplier_credits_preserved": True,
        "not_verified": [
            "model fee reservation/dispatch/continuation",
            "full worker and saved mixed publication",
            "hosted or real-provider path",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    proof = Proof(args.container, args.output / "operations.json")
    try:
        proof.check_container()
        result = verify(proof)
        (args.output / "summary.json").write_text(encoded(result), encoding="utf-8")
        print(encoded(result))
    finally:
        (args.output / "calls.json").write_text(
            json.dumps(proof.calls, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
