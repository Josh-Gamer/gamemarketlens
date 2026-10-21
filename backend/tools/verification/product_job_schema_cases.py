"""Private-row/transition tests only; not protected admission or capacity proof."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.product_job_schema import TABLES


def rejected(connection, statement, parameters, sqlstate):
    transaction = connection.begin_nested()
    try:
        connection.execute(text(statement), parameters)
    except DBAPIError as error:
        assert error.orig.sqlstate == sqlstate
        transaction.rollback()
    else:
        transaction.rollback()
        raise AssertionError("Unsafe queue mutation accepted.")


def seed(connection, owner, *, accepted=None):
    accepted = accepted or datetime.now(UTC) - timedelta(minutes=2)
    request = uuid4()
    # Schema fixtures deliberately do not claim to be validated execution input.
    command, quote = b'{"synthetic":"command"}', b'{"synthetic":"quote"}'
    connection.execute(
        text(
            "INSERT INTO gmi.product_jobs("
            "owner_user_id,request_id,request_sha256,command_sha256,quote_sha256,"
            "command_content,quote_content,kind,state,revision,fence,accepted_at,"
            "wait_deadline,execution_seconds,session_id,credential_digest,"
            "session_policy,session_deadline,reservation_day,reservation_pending,"
            "reserved_units) VALUES("
            ":owner,:request,:request_hash,:command_hash,:quote_hash,"
            ":command,:quote,'report','queued',1,0,:accepted,:wait,2580,"
            ":session,:credential,'synthetic-policy',:session_end,:day,true,1234)"
        ),
        dict(
            owner=owner,
            request=request,
            request_hash="a" * 64,
            command_hash=sha256(command).hexdigest(),
            quote_hash=sha256(quote).hexdigest(),
            command=command,
            quote=quote,
            accepted=accepted,
            wait=accepted + timedelta(minutes=30),
            session=uuid4(),
            credential=bytes(32),
            session_end=accepted + timedelta(hours=1),
            day=accepted.date(),
        ),
    )
    return request


CLOSE = (
    "UPDATE gmi.product_jobs SET revision=revision+1,state='cancelled',"
    "closed_at=clock_timestamp(),command_content=NULL,quote_content=NULL,"
    "credential_digest=NULL,reservation_pending=false "
    "WHERE owner_user_id=:owner AND request_id=:request"
)
CLAIM = (
    "UPDATE gmi.product_jobs SET revision=revision+1,state='processing',fence=fence+1,"
    "worker_id=:worker,claimed_at=:start,lease_expires_at=:lease,"
    "execution_started_at=:start,execution_deadline=:deadline,"
    "reservation_pending=false,phase='preparation' "
    "WHERE owner_user_id=:owner AND request_id=:request AND state='queued'"
)


def verify(resources):
    admin, runtime, *_rest, owners = resources
    passed = []
    # Real restricted login principals receive no direct queue-table authority.
    for engine in (
        runtime.authenticated_engine,
        runtime.operator_engine,
        runtime.pre_auth_engine,
        runtime.auth_engine,
    ):
        with engine.begin() as c:
            for table in TABLES:
                rejected(c, f"SELECT * FROM gmi.{table}", {}, "42501")
                assert not c.scalar(
                    text(
                        "SELECT has_table_privilege(current_user,:table,"
                        "'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')"
                    ),
                    dict(table="gmi." + table),
                )
    passed.append("all four restricted principals denied direct queue reads/writes")
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        control = (
            c.execute(text("SELECT * FROM gmi.product_queue_control WHERE singleton=1"))
            .mappings()
            .one()
        )
        assert control["revision"] == 1
        assert not control["accepting"] and not control["claiming"]
        assert all(
            control[name] is None
            for name in control
            if name not in {"singleton", "revision", "accepting", "claiming"}
        )
        rejected(
            c,
            "UPDATE gmi.product_queue_control SET accepting=true WHERE singleton=1",
            {},
            "23514",
        )
        owner = owners[0]
        request = seed(c, owner)
        parameters = dict(owner=owner, request=request)
        for assignment in (
            "request_sha256=repeat('b',64)",
            "execution_seconds=2581",
            "wait_deadline=wait_deadline+interval '1 second'",
            "command_content=convert_to('{}','UTF8')",
            "quote_content=convert_to('{}','UTF8')",
            "session_id=gen_random_uuid()",
        ):
            rejected(
                c,
                "UPDATE gmi.product_jobs SET revision=revision+1,"
                + assignment
                + " WHERE owner_user_id=:owner AND request_id=:request",
                parameters,
                "P0001",
            )
        duplicate = c.begin_nested()
        try:
            seed(c, owner)
        except DBAPIError as error:
            assert error.orig.sqlstate == "23505"
            duplicate.rollback()
        else:
            duplicate.rollback()
            raise AssertionError("Two outstanding products for one owner.")
        rejected(
            c,
            "UPDATE gmi.product_jobs SET revision=revision+1,state='cancelled',"
            "closed_at=clock_timestamp(),reservation_pending=false "
            "WHERE owner_user_id=:owner AND request_id=:request",
            parameters,
            "23514",
        )
        assert c.execute(text(CLOSE), parameters).rowcount == 1
        closed = (
            c.execute(
                text("SELECT * FROM gmi.product_jobs WHERE request_id=:request"),
                parameters,
            )
            .mappings()
            .one()
        )
        assert closed["command_content"] is None
        assert closed["quote_content"] is None
        assert closed["credential_digest"] is None
        assert closed["request_sha256"] == "a" * 64
        assert not closed["reservation_pending"]
        rejected(
            c,
            "UPDATE gmi.product_jobs SET revision=revision+1 "
            "WHERE owner_user_id=:owner AND request_id=:request",
            parameters,
            "P0001",
        )
        passed.append(
            "immutable request/quote/time; one active owner; terminal input purge"
        )
        request = seed(c, owner)
        parameters = dict(owner=owner, request=request)
        worker = uuid4()
        now = datetime.now(UTC)
        assert (
            c.execute(
                text(CLAIM),
                parameters
                | dict(
                    worker=worker,
                    start=now - timedelta(seconds=10),
                    lease=now - timedelta(seconds=1),
                    deadline=now - timedelta(seconds=10) + timedelta(seconds=2580),
                ),
            ).rowcount
            == 1
        )
        rejected(
            c,
            "UPDATE gmi.product_jobs SET revision=revision+1,"
            "lease_expires_at=clock_timestamp()+interval '30 seconds' "
            "WHERE owner_user_id=:owner AND request_id=:request",
            parameters,
            "P0001",
        )
        rejected(
            c,
            "UPDATE gmi.product_jobs SET revision=revision+1,state='recovering',"
            "worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL "
            "WHERE owner_user_id=:owner AND request_id=:request",
            parameters,
            "P0001",
        )
        c.execute(
            text(
                "UPDATE gmi.product_jobs SET revision=revision+1,state='recovering',"
                "fence=fence+1,worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            parameters,
        )
        c.execute(
            text(
                "UPDATE gmi.product_jobs SET revision=revision+1,state='processing',"
                "fence=fence+1,worker_id=:worker,claimed_at=clock_timestamp(),"
                "lease_expires_at=clock_timestamp()+interval '30 seconds' "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            parameters | dict(worker=uuid4()),
        )
        assert (
            c.execute(
                text(
                    "UPDATE gmi.product_jobs SET revision=revision+1,"
                    "phase='publication' "
                    "WHERE owner_user_id=:owner AND request_id=:request "
                    "AND worker_id=:worker AND fence=1"
                ),
                parameters | dict(worker=worker),
            ).rowcount
            == 0
        )
        rejected(
            c,
            "UPDATE gmi.product_jobs SET revision=revision+1,"
            "execution_deadline=execution_deadline+interval '1 second' "
            "WHERE owner_user_id=:owner AND request_id=:request",
            parameters,
            "P0001",
        )
        passed.append(
            "expired lease cannot renew; fenced worker predicate; fixed execution clock"
        )
        # Even the restricted function owner cannot rewrite event receipts.
        for operation in ("UPDATE", "DELETE", "TRUNCATE"):
            assert not c.scalar(
                text("SELECT has_table_privilege(current_user,:table,:operation)"),
                dict(table="gmi.product_job_events", operation=operation),
            )
        passed.append(
            "event receipts are append-only for the restricted function owner"
        )
    return passed
