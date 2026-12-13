"""Cross-principal registration gates on the same isolated SC125 extension."""

import json
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Declaration,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
)
from game_market_intel.storage.postgresql import experiment_registration as registry
from tools.verification.automatic_plan_pg import transaction
from tools.verification.experiment_pg import Lab, inventory, propose


def closed(runtime):
    for name in ("authenticated", "pre_auth", "auth"):
        engine = getattr(runtime, name + "_engine")
        assert (
            admit_application_database(engine, name)
            == "gml-security-v125-coverage-editions"
        )
        with engine.connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            registry.require_closed(c)
    print("OK unextended SC125 three application principals, no dynamic commands")


def frozen(pair):
    return FixedMaterial(
        canonical=pair.canonical, baseline=pair.baseline, result=pair.result
    )


def apply(runtime, proof, wire, seconds=240):
    with transaction(runtime, proof) as s:
        record = registry.register(s, proof.owner, wire)
    with runtime.operator_engine.begin() as c:
        grant = registry.authorize(c, record, propose(record, seconds))
    return Lab(runtime, proof, grant)


def admission(
    task, admin, migration, runtime, proofs, saved, spare, denied, race, balances
):
    proof, other = proofs
    baseline = balances(admin, proof.owner)
    with migration.begin() as c:
        wire = inventory(c, task, proof.owner, saved)
        pending = inventory(c, task, proof.owner, spare)
    request = Declaration.parse(wire)
    old = Declaration.parse(pending)
    assert request.spec.original_sha256 != old.spec.original_sha256
    assert request.spec.evidence_sha256 != old.spec.evidence_sha256
    assert request.subject_sha256 != old.subject_sha256
    assert request.spec.graph_sha256 != old.spec.graph_sha256
    assert request.spec.workflow == old.spec.workflow
    with runtime.authenticated_engine.connect() as c:
        try:
            registry.require_closed(c)
        except ValueError:
            pass
        else:
            raise AssertionError("An experimental catalog passed as closed.")

    def submit(data, login=proof):
        with transaction(runtime, login) as s:
            return registry.register(s, login.owner, data)

    denied(lambda: submit(wire, other))
    changed = request.model_copy(update={"subject_sha256": old.subject_sha256})
    denied(lambda: submit(changed.model_dump_json().encode()))
    blocked = submit(pending)
    with runtime.operator_engine.begin() as c:
        registry.revoke_pending(c, blocked)

    def approve(item, decision):
        with runtime.operator_engine.begin() as c:
            return registry.authorize(c, item, decision)

    denied(lambda: approve(blocked, propose(blocked)))
    denied(lambda: submit(pending))
    record = submit(wire)
    assert record == submit(wire)
    option = propose(record)
    trial = Lab(runtime, proof, option.grant)
    denied(trial.enter, "P0002")
    denied(trial.take, "P0002")
    for a in ("reserve", "dispatch", "settle", "publish", "authorize", "pdf"):
        denied(lambda: trial.call(a), "P0002")

    def tamper(*, operator=True, budget=None, registration=None):
        grant = option.grant.model_dump(mode="json")
        if budget is not None:
            grant["budget"] = budget
        params = dict(
            o=proof.owner,
            r=registration or record.registration_id,
            d=record.declaration.key,
            v=json.dumps(
                dict(
                    grant=grant,
                    binding=option.grant.binding,
                    operations=[str(i) for i in option.operations],
                )
            ),
        )
        engine = runtime.operator_engine if operator else runtime.authenticated_engine
        with engine.begin() as c:
            c.execute(
                text("SELECT gmi.decide_experiment_sample(:o,:r,:d,CAST(:v AS jsonb))"),
                params,
            )

    denied(lambda: tamper(operator=False), "42501")
    denied(lambda: tamper(budget=0))
    denied(lambda: tamper(registration=uuid4()))
    with admin.connect() as c:
        for table in ("lab_runs", "model_queue", "lab_events"):
            assert (
                c.exec_driver_sql("SELECT count(*) FROM gmi." + table).scalar_one() == 0
            )
    assert baseline == balances(admin, proof.owner)
    issued = race(lambda: approve(record, option))
    assert issued == option.grant
    denied(lambda: approve(record, propose(record)))
    assert baseline == balances(admin, proof.owner)
    print("OK distinct subject, original, evidence, graph. Closed until one grant")
    return trial
