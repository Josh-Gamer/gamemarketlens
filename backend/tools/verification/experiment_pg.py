"""Linux namespace only. Synthetic fixed-input permits on a fresh SC125 database.

The lab has no user-specified connection, sample, price, model or code input.
The reviewed synthetic replay is the admission authority, not a live uniform
research window. No production revision or runtime catalog includes this DDL.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4, uuid5

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    MAXIMUM,
    PLAN,
    SLOTS,
    Grant,
    Spec,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
)
from game_market_intel.research_reports.quality_pair.experiment_worker import (
    Claim,
    Snapshot,
    advance,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql import coverage_editions_catalog as schema
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.automatic_plan_pg import transaction
from tools.verification.controlled_policy_cases import APPLY, READ, parameters
from tools.verification.daily_product_pipeline_setup import configure_local_cost
from tools.verification.experiment_command import COMMAND
from tools.verification.experiment_schema import HASH, TABLES
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.product_job_endpoint_cases import CONFIGURE
from tools.verification.r6_browser_database import database, namespace_suffix

CALL = text("SELECT gmi.lab_command(:owner,:id,:a,CAST(:b AS jsonb))")


def setup(runtime, proofs):
    op = runtime.operator_engine
    with Session(op) as s:
        args = dict(limit=10_000_000_000, concurrent=2, enabled=False)
        for proof in proofs:
            configure_local_cost(
                s,
                calibrated_cost_policy(),
                **args,
                owner=proof.owner,
                owner_limit=10_000_000_000,
                eligible=True,
            )
        key = s.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        assert s.scalar(
            text("SELECT gmi.configure_model_risk(:d,true,2,3,10000000000)"),
            dict(d=key),
        )
        state = s.scalar(READ)
        assert s.scalar(APPLY, parameters(state, manual=False))["daily_version"]
        configure_local_cost(s, calibrated_cost_policy(), **(args | dict(enabled=True)))
        s.commit()
    with op.begin() as c:
        rev = c.scalar(
            text("SELECT gmi.read_product_queue_control(:id)"), dict(id=uuid4())
        )["revision"]
        config = dict(
            revision=rev + 1,
            accepting=True,
            claiming=True,
            maximum_nonterminal=20,
            maximum_progress=2,
            accepted_per_minute=20,
            accepted_per_owner_minute=3,
            wait_seconds=1800,
            lease_seconds=30,
            recovery_batch=10,
        )
        assert (
            c.scalar(
                text(CONFIGURE),
                dict(request=uuid4(), expected=rev, value=json.dumps(config)),
            )
            == config
        )
        assert c.scalar(READ)["daily_version"]


def check_target(c, task):
    attest_offline_cli_guards()
    suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
    if c.engine.url.host != "127.0.0.1" or c.exec_driver_sql(
        "SELECT current_database(),host(inet_server_addr()),"
        "current_setting('server_version_num')"
    ).one() != ("gmi_g16w_" + suffix, "127.0.0.1", "180007"):
        raise ValueError("Wrong task database.")


def install(c, task):
    check_target(c, task)
    schema.admit_catalog(c)
    full = schema.catalog_fingerprint(schema.snapshot(c, compact=False))
    if full != schema.FULL_SHA256:
        raise ValueError("Full SC125 fingerprint differs.")
    sql = c.exec_driver_sql
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(TABLES)
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql(HASH, execution_options={"no_parameters": True})
    sql(COMMAND, execution_options={"no_parameters": True})
    sql(
        "REVOKE ALL ON FUNCTION gmi.lab_compact(jsonb),gmi.lab_digest(jsonb),"
        "gmi.lab_command(uuid,uuid,text,jsonb) FROM PUBLIC"
    )
    sql(
        "GRANT EXECUTE ON FUNCTION gmi.lab_command(uuid,uuid,text,jsonb) "
        "TO gmi_authenticated_runtime,gmi_operator_runtime"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")


def enroll(c, task, owner, declaration, approved, seconds=240):
    """Fixture-side grant issued once, independently of the authenticated role."""
    check_target(c, task)
    spec = Spec.model_validate_json(declaration)
    replay = approved.result
    replay.verify(approved.run)
    visible = replay.delivery.first_visible
    if (
        spec != replay.spec
        or not visible
        or visible.state not in ("complete", "partial")
    ):
        raise ValueError("Unapproved fixed inputs.")
    approved.closure.verify(
        approved.run,
        replay.editions,
        disposition="completed" if visible.state == "complete" else "partial",
    )
    now = c.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)
    grant = Grant(
        grant_id=uuid4(),
        owner=owner,
        spec_sha256=spec.root,
        plan_sha256=PLAN,
        policy_revision=39,
        pricing_sha256=POSTREVIEW_POLICY,
        budget=MAXIMUM,
        opened=now,
        deadline=now + timedelta(seconds=seconds),
        revoked=None,
        closed=None,
    )
    plan = []
    for slot, step in zip(SLOTS, replay.steps, strict=True):
        plan.append(
            dict(
                id=str(uuid5(grant.grant_id, f"{grant.binding}/{slot.ordinal}")),
                slot=slot.model_dump(mode="json"),
                cap=slot.node.output_cap,
                due=slot.node.reserve,
                input=step.input_sha256 if step else None,
                output=step.output_sha256 if step else None,
                decision=step.decision if step else "skipped",
            )
        )
    material = (
        FixedMaterial(
            canonical=approved.canonical, baseline=approved.baseline, result=replay
        )
        .model_dump_json()
        .encode()
    )
    checksum = sha256(material).hexdigest()
    FixedMaterial.restore(material, checksum, spec)
    publication = dict(
        material_sha256=checksum,
        status=approved.closure.status,
        readings=[r.model_dump(mode="json") for r in replay.editions],
        pdf=[r.edition_sha256 for r in (*approved.baseline, *visible.readings)],
    )
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    c.execute(
        text(
            "INSERT INTO gmi.lab_runs(id,owner_id,spec,admission,plan,"
            "binding,publication,deadline,head,material) "
            "VALUES(:id,:owner,CAST(:s AS jsonb),"
            "CAST(:g AS jsonb),CAST(:p AS jsonb),:binding,"
            "CAST(:pub AS jsonb),:deadline,:head,:material)"
        ),
        dict(
            id=grant.grant_id,
            owner=owner,
            s=spec.model_dump_json(),
            g=grant.model_dump_json(),
            p=json.dumps(plan),
            binding=grant.binding,
            pub=json.dumps(publication),
            deadline=grant.deadline,
            head=spec.root,
            material=material,
        ),
    )
    c.exec_driver_sql("RESET ROLE")
    return grant


class Lab:
    def __init__(self, runtime, proof, grant):
        self.runtime = runtime
        self.proof = proof
        self.grant = grant
        self.approved = None
        self.calls = {}

    def restore(self, body, spec):
        data = self.call("restore", body, operator=True)
        self.approved = FixedMaterial.restore(
            data["material"].encode(), data["sha256"], spec
        )

    def args(self, a, b):
        return dict(
            owner=self.grant.owner, id=self.grant.grant_id, a=a, b=json.dumps(b)
        )

    def call(self, a, b=None, *, operator=False, proof=None):
        args = self.args(a, {} if b is None else b)
        if operator:
            with self.runtime.operator_engine.begin() as c:
                return c.scalar(CALL, args)
        with transaction(self.runtime, proof or self.proof) as s:
            return s.scalar(CALL, args)

    def read(self):
        return Snapshot.model_validate_json(json.dumps(self.call("read")))

    def enter(self):
        self.call("enter", dict(binding=self.grant.binding))

    def take(self):
        raw = self.call("take", dict(binding=self.grant.binding))
        lease = Claim.model_validate_json(json.dumps(raw))
        self.restore(self.body(lease), lease.snapshot.run.spec)
        return lease

    def body(self, claim, op=None):
        body = dict(permit=claim.permit.get_secret_value(), fence=claim.lease.fence)
        if op:
            body["operation"] = op.model_dump(mode="json")
        return body

    def exchange(self, claim, action, op, key):
        body = self.body(claim, op)
        if key:
            body["confirmation"] = str(key)
        if action == "publish":
            body.update(
                head=claim.snapshot.run.head,
                readings=[
                    r.model_dump(mode="json") for r in self.approved.result.editions
                ],
            )
        return Snapshot.model_validate_json(json.dumps(self.call(action, body)))

    def confirm(self, claim, op):
        return UUID(self.call("confirm", self.body(claim, op), operator=True))

    def invoice(self, op, step):
        # Independent mock supplier. No consumption of database balances,
        # computed charge or receipt. Keep the invoice even on bind failure.
        assert op.operation_id not in self.calls
        source = 1100 + op.slot.ordinal
        target = 200 + op.slot.ordinal
        bill = dict(
            model="gpt-6-luna",
            service_tier="default",
            usage=dict(
                input_tokens=source,
                output_tokens=target,
                total_tokens=source + target,
                input_tokens_details=dict(cache_write_tokens=0, cached_tokens=0),
                output_tokens_details=dict(reasoning_tokens=0),
            ),
        )
        self.calls[op.operation_id] = (
            source * 100 + target * 500,
            dict(
                operation=op.model_dump(mode="json"),
                output=step.output_sha256,
                bill=bill,
            ),
        )
        return bill

    def observe(self, claim, op, step):
        invoice = self.invoice(op, step)
        self.call(
            "observe",
            self.body(claim, op) | dict(bill=invoice, output=step.output_sha256),
            operator=True,
        )

    def step(self, claim):
        saved = advance(
            claim,
            self.approved.result,
            self.exchange,
            lambda op: self.confirm(claim, op),
            lambda op, step: self.observe(claim, op, step),
        )
        return claim.model_copy(update={"snapshot": saved})


def verify(task: UUID):
    if not __debug__:
        raise RuntimeError("Assertions required.")
    from tools.verification.experiment_cases import cases

    name = "gmi-r6-" + task.hex[:12]
    namespace_suffix(name, task)
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        with database(name, namespace_task=task, server_version=180007) as resources:
            admin, runtime, url, roles, *_ = resources
            migration = pg.create_postgresql_engine(
                pg._role_specific_url(url, pg._principal(roles, "migration"))
            )
            try:

                def deploy(*args):
                    with migration.begin() as c:
                        check_target(c, task)
                        pg._run_alembic(c, "upgrade", schema.REVISION)

                proofs, *_ = prepare(
                    resources,
                    Path("/tmp") / task.hex,
                    schema_preparation=deploy,
                    approved_costs=True,
                )
                with migration.begin() as c:
                    install(c, task)
                print("OK isolated SC125 catalog before lab extension", flush=True)
                setup(runtime, proofs)
                cases(task, admin, migration, runtime, proofs)
            finally:
                migration.dispose()


if __name__ == "__main__":
    verify(UUID(sys.argv[1]))
