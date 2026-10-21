"""Restricted control/polling tests; enqueue/dispatch are separate acceptance."""

import json
from uuid import UUID, uuid4

from sqlalchemy import text

from tools.verification.automatic_plan_pg import transaction
from tools.verification.product_job_schema_cases import rejected, seed

READ = "SELECT gmi.read_product_job(:owner,:request)"
LIST = "SELECT gmi.list_product_jobs(:owner,:limit,:before,:request)"
CONTROL = "SELECT gmi.read_product_queue_control(:request)"
CONFIGURE = (
    "SELECT gmi.configure_product_queue_control("
    ":request,:expected,CAST(:value AS jsonb))"
)


def verify(resources, proofs):
    admin, runtime, *_rest, owners = resources
    passed = []
    config = dict(
        revision=2,
        accepting=False,
        claiming=False,
        maximum_nonterminal=20,
        maximum_progress=2,
        accepted_per_minute=20,
        accepted_per_owner_minute=3,
        wait_seconds=1800,
        lease_seconds=30,
        recovery_batch=10,
    )
    request = uuid4()
    parameters = dict(request=request, expected=1, value=json.dumps(config))
    with runtime.operator_engine.begin() as c:
        assert c.scalar(text(CONTROL), dict(request=uuid4()))["revision"] == 1
        assert c.scalar(text(CONFIGURE), parameters) == config
        assert c.scalar(text(CONFIGURE), parameters) == config
        rejected(c, CONFIGURE, parameters | dict(request=uuid4()), "P0001")
        rejected(
            c,
            CONFIGURE,
            parameters | dict(value=json.dumps(config | dict(wait_seconds=1801))),
            "P0001",
        )
        invalid = dict(config, revision=3, maximum_progress=21)
        rejected(
            c,
            CONFIGURE,
            dict(request=uuid4(), expected=2, value=json.dumps(invalid)),
            "23514",
        )
        assert c.scalar(text(CONTROL), dict(request=uuid4())) == config
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE action='configured'"
                )
            )
            == 1
        )
    for engine in (
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
    ):
        with engine.begin() as c:
            rejected(c, CONTROL, dict(request=uuid4()), "42501")
            rejected(c, CONFIGURE, parameters, "42501")
    # The privileged fixture login is not a substitute for the dedicated operator.
    with admin.begin() as c:
        rejected(c, CONTROL, dict(request=uuid4()), "P0001")
    passed.append("operator-only compare-and-swap; exact replay; no repeated receipt")
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        foreign_request = seed(c, owners[1])
        own = c.execute(
            text(
                "SELECT request_id FROM gmi.product_jobs WHERE owner_user_id=:owner "
                "AND closed_at IS NULL"
            ),
            dict(owner=owners[0]),
        ).scalar_one()
    with admin.connect() as c:
        sessions_before = c.execute(
            text(
                "SELECT session_id,idle_expires_at,last_seen_at "
                "FROM gmi.application_sessions ORDER BY session_id"
            )
        ).all()
    with transaction(runtime, proofs[0]) as s:
        current = s.scalar(text(READ), dict(owner=owners[0], request=own))
        assert current["state"] == "processing"
        assert set(current) == {
            "request_id",
            "kind",
            "state",
            "phase",
            "revision",
            "accepted_at",
            "wait_deadline",
            "execution_started_at",
            "execution_deadline",
            "closed_at",
            "cancellation_requested_at",
            "report_id",
        }
        assert (
            s.scalar(text(READ), dict(owner=owners[0], request=foreign_request)) is None
        )
        assert s.scalar(text(READ), dict(owner=owners[0], request=uuid4())) is None
        rejected(s, READ, dict(owner=owners[1], request=foreign_request), "P0001")
        page = s.scalar(
            text(LIST), dict(owner=owners[0], limit=1, before=None, request=None)
        )
        assert len(page) == 1
        assert UUID(page[0]["request_id"]) == own
        next_page = s.scalar(
            text(LIST),
            dict(owner=owners[0], limit=50, before=page[0]["accepted_at"], request=own),
        )
        assert len(next_page) == 1 and next_page[0]["state"] == "cancelled"
        for change in (dict(limit=51), dict(before=page[0]["accepted_at"])):
            rejected(
                s,
                LIST,
                dict(owner=owners[0], limit=1, before=None, request=None) | change,
                "P0001",
            )
        s.execute(
            text(
                "SELECT set_config('app.password_deadline',"
                "(clock_timestamp()-interval '1 second')::text,true)"
            )
        )
        rejected(s, READ, dict(owner=owners[0], request=own), "P0001")
    with runtime.authenticated_engine.begin() as c:
        rejected(c, READ, dict(owner=owners[0], request=own), "P0001")
    with runtime.operator_engine.begin() as c:
        rejected(c, READ, dict(owner=owners[0], request=own), "42501")
    with admin.connect() as c:
        sessions_after = c.execute(
            text(
                "SELECT session_id,idle_expires_at,last_seen_at "
                "FROM gmi.application_sessions ORDER BY session_id"
            )
        ).all()
    assert sessions_after == sessions_before
    passed.append(
        "owned bounded pagination; foreign IDs hidden; stale/no proof refused"
    )
    passed.append("polling does not renew sessions or return private execution fields")
    return passed
