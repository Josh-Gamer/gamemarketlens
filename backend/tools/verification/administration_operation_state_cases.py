"""Native current-state projections; synthetic rows, no provider recovery claim."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
from sqlalchemy import insert, text

from game_market_intel.administration_operation_state import IncidentOperationState
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportRow,
)
from tools.verification import administration_http_cases as http
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_incident_cases import isolate
from tools.verification.administration_incident_read_cases import request
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.publication_fixtures import canonical
from tools.verification.r6_browser_contract import ORIGIN


def seed_operation(c, kind, statement, operation, common):
    # Exercise the real insert guard, one ready permit per owner at a time.
    values = {**common, "kind": kind, "op": operation}
    c.execute(
        text(
            "INSERT INTO gmi.model_queue(kind,operation_id,owner_user_id,"
            "session_id,credential_digest,session_policy,state,created_at,deadline) "
            "VALUES(:kind,:op,:o,:session,:credential,'synthetic-state','ready',"
            "clock_timestamp()-interval '10 minutes',"
            "clock_timestamp()+interval '15 seconds')"
        ),
        values,
    )
    c.execute(statement, values)
    state = c.execute(
        text("SELECT state FROM gmi.model_queue WHERE kind=:kind AND operation_id=:op"),
        values,
    ).scalar_one()
    assert state == "running"
    c.execute(
        text(
            "UPDATE gmi.model_queue SET state=:state,"
            "deadline=clock_timestamp()-interval '5 minutes',"
            "finished_at=clock_timestamp() WHERE kind=:kind AND operation_id=:op"
        ),
        {
            **values,
            "state": {
                "research": "expired",
                "translation": "finished",
                "strategy": "cancelled",
            }[kind],
        },
    )


def seed_records(admin, owner, product, session, original, *, reuse_saved=False):
    """Seed historical projections through the unchanged queue insert guard."""
    candidate = normalize_joint_publication(
        AutomaticReportHistorySaveRequest(
            operation=original.descriptor.operation,
            rendered_markdown=original.markdown,
            json_export=original,
            run_metadata=joint_run_metadata(original),
            operation_metadata=JointOperationMetadata(
                run_id=UUID(int=173),
                manifest_id=UUID(int=171),
                scope_sha256=original.descriptor.scope.sha256,
            ),
            regeneration_descriptor=original.descriptor,
        )
    )
    with admin.begin() as c:
        # A second scenario explicitly reuses only the controls and saved fixture.
        # New operations still pass the unchanged queue and reservation guards.
        if reuse_saved:
            assert c.scalar(text("SELECT count(*) FROM gmi.research_cost_control")) == 1
            assert c.scalar(text("SELECT count(*) FROM gmi.model_risk_control")) == 1
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.automatic_reports "
                        "WHERE owner_user_id=:owner AND report_id=:report"
                    ),
                    dict(owner=owner, report=candidate.report_id),
                )
                == 1
            )
        else:
            c.execute(
                text(
                    "INSERT INTO gmi.research_cost_control"
                    "(singleton,policy,enabled,limit_units,max_active) "
                    "VALUES(1,'{}',false,1000000,2)"
                )
            )
            c.execute(
                text("INSERT INTO gmi.model_risk_control VALUES(1,true,2,12,1000000)")
            )
            c.execute(
                insert(AutomaticReportRow.__table__).values(
                    **pg._report_projection(candidate, owner, datetime.now(UTC))
                )
            )
        ids = dict(
            c.execute(
                text(
                    "SELECT kind,operation_id FROM gmi.daily_product_operations "
                    "WHERE owner_user_id=:o AND attempt_id=:p"
                ),
                dict(o=owner, p=product),
            ).all()
        )
        ids["strategy"] = uuid4()
        isolate(c, owner, "strategy", ids["strategy"], product)
        common = dict(
            o=owner,
            report=candidate.report_id,
            session=session,
            hash="a" * 64,
            credential=b"D" * 32,
        )
        c.execute(
            text(
                "SELECT set_config('app.password_session_id',:session,true),"
                "set_config('app.password_credential_digest',:credential,true),"
                "set_config('app.password_policy_version','synthetic-state',true)"
            ),
            dict(session=str(session), credential=common["credential"].hex()),
        )
        # Markers in excluded columns must never appear in protected responses.
        seed_operation(
            c,
            "research",
            text(
                "INSERT INTO gmi.research_cost_operations(operation_id,owner_user_id,"
                "policy,closed,slot_released,extraction_state,synthesis_state,"
                "extraction_reserved,synthesis_reserved,extraction_spent) "
                "VALUES(:op,:o,'{\"DO_NOT_PROJECT\": true}',true,true,'settled',"
                "'dispatched',100,200,4)"
            ),
            ids["research"],
            common,
        )
        seed_operation(
            c,
            "translation",
            text(
                "INSERT INTO gmi.report_translation_attempts(attempt_id,owner_user_id,"
                "report_id,binding,policy,reserved_units,progress,slot_released,"
                "session_id,credential_digest,session_policy) "
                "VALUES(:op,:o,:report,'{\"DO_NOT_PROJECT\": true}','{}',"
                "300,'uncertain',true,:session,:credential,'synthetic-state')"
            ),
            ids["translation"],
            common,
        )
        seed_operation(
            c,
            "strategy",
            text(
                "INSERT INTO gmi.strategy_attempts(run_id,owner_user_id,report_id,"
                "binding_sha256,plan,state,synthesis_state,review_state,"
                "synthesis_reserved,review_reserved,synthesis_spent,slot_released,"
                "session_id,credential_digest,session_policy) "
                "VALUES(:op,:o,:report,:hash,'{\"DO_NOT_PROJECT\": true}','failed',"
                "'settled','released',400,500,12,true,:session,:credential,'synthetic-state')"
            ),
            ids["strategy"],
            common,
        )
        for kind, operation in ids.items():
            stage = "translation" if kind == "translation" else "extraction"
            c.execute(
                text(
                    "INSERT INTO gmi.model_executions(kind,operation_id,owner_user_id,"
                    "stage,binding,response_id,observation,remote_status) "
                    "VALUES(:kind,:op,:o,:stage,'{\"DO_NOT_PROJECT\": true}',:response,"
                    "'{\"DO_NOT_PROJECT\": true}',:status)"
                ),
                dict(
                    o=owner,
                    kind=kind,
                    op=operation,
                    stage=stage,
                    response="resp_synthetic_" + uuid4().hex,
                    status={
                        "research": "completed",
                        "translation": "in_progress",
                        "strategy": "failed",
                    }[kind],
                ),
            )
        c.execute(
            text(
                "INSERT INTO gmi.model_executions(kind,operation_id,owner_user_id,"
                "stage,binding) VALUES('research',:op,:o,'synthesis',"
                "'{\"DO_NOT_PROJECT\": true}')"
            ),
            dict(o=owner, op=ids["research"]),
        )


async def exercise(resources, app, tokens, item, product, ordinary, original):
    admin, *_ = resources
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        headers = await http.headers(client, tokens[0])
        payload = {"incident_id": str(item)}
        before = snapshot_data(admin)
        absent = await request(
            client, headers, "state", payload, IncidentOperationState
        )
        assert len(absent.operations) == 2
        assert all(
            o.ledger is None and o.queue is None and o.remote == ()
            for o in absent.operations
        )
        assert snapshot_data(admin) == before
        seed_records(admin, ordinary.owner, product, ordinary.session, original)
        before = snapshot_data(admin)
        # Hold every target execution record; SELECT projections must not wait.
        with admin.connect() as c:
            tx = c.begin()
            c.execute(text("SELECT 1 FROM gmi.research_cost_control FOR UPDATE"))
            c.execute(
                text("SELECT 1 FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                dict(o=ordinary.owner),
            )
            for table in (
                "research_cost_operations",
                "report_translation_attempts",
                "strategy_attempts",
                "model_queue",
                "model_executions",
                "model_risk_isolations",
                "administration_incidents",
            ):
                c.execute(
                    text(
                        f"SELECT 1 FROM gmi.{table} WHERE owner_user_id=:o FOR UPDATE"
                    ),
                    dict(o=ordinary.owner),
                )
            async with asyncio.timeout(3):
                state = await request(
                    client, headers, "state", payload, IncidentOperationState
                )
            tx.rollback()
        assert state.owner_user_id == ordinary.owner
        assert [o.operation_kind for o in state.operations] == [
            "research",
            "strategy",
            "translation",
        ]
        research, strategy, translation = state.operations
        assert research.queue.state == "expired" and research.ledger.slot_released
        assert research.remote[0].status == "completed"
        assert research.remote[1].status == "unknown"
        assert research.isolation.remote_status_known_at is not None
        assert research.ledger.stages[0].actual_units == 4
        assert research.ledger.stages[1].actual_units is None
        assert research.ledger.stages[1].held_units == 200
        assert strategy.queue.state == "cancelled" and strategy.ledger.slot_released
        assert [(s.actual_units, s.held_units) for s in strategy.ledger.stages] == [
            (12, 0),
            (None, 0),
        ]
        assert (
            translation.queue.state == "finished" and translation.ledger.slot_released
        )
        assert translation.remote[0].status == "in_progress"
        assert translation.ledger.stages[0].state == "uncertain"
        assert translation.ledger.stages[0].actual_units is None
        assert translation.ledger.stages[0].held_units == 300
        assert snapshot_data(admin) == before
        # Both existing and missing IDs are protected before target lookup.
        ordinary_headers = await http.headers(client, tokens[2])
        before = snapshot_data(admin)
        for identifier in (item, uuid4()):
            response = await client.post(
                INCIDENT_PATH + "/state",
                headers=ordinary_headers,
                json={"incident_id": str(identifier)},
            )
            assert response.status_code == 403 and response.json()["data"] is None
        # The jar currently belongs to the ordinary account; old administrator
        # CSRF must fail before any lookup, even for a missing incident.
        mismatched = await client.post(
            INCIDENT_PATH + "/state",
            headers=headers,
            json={"incident_id": str(uuid4())},
        )
        assert mismatched.status_code == 403 and mismatched.json()["data"] is None
        assert snapshot_data(admin) == before
        headers = await http.headers(client, tokens[0])
        before = snapshot_data(admin)
        missing = await client.post(
            INCIDENT_PATH + "/state",
            headers=headers,
            json={"incident_id": str(uuid4())},
        )
        assert missing.status_code == 409, ("missing", missing.status_code)
        assert missing.json()["data"] is None
        assert snapshot_data(admin) == before


def verify(resources, elevated, ordinary):
    admin, *_ = resources
    with admin.connect() as c:
        item, product = c.execute(
            text(
                "SELECT incident_id,subject_id FROM gmi.administration_incidents "
                "WHERE owner_user_id=:o AND scope='product'"
            ),
            dict(o=ordinary.owner),
        ).one()
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    # The canonical offline fixture owns its event loop; build it before HTTP.
    original = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    provider_calls = []
    with http.cookie_bindings(admin, (*elevated, ordinary), codec) as tokens:
        app = http.make_app(resources, codec, provider_calls)
        asyncio.run(exercise(resources, app, tokens, item, product, ordinary, original))
    assert provider_calls == []
    return dict(
        incident_current_state_all_three_operation_families=True,
        incident_current_state_missing_records_remain_unknown=True,
        incident_current_state_release_remote_and_fees_independent=True,
        incident_current_state_no_target_locks_or_writes=True,
        incident_current_state_excludes_private_columns=True,
        incident_current_state_guard_and_missing_id_refusal=True,
        incident_current_state_provider_calls=0,
    )
