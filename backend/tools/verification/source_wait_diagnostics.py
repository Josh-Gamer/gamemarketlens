"""Observe only lock metadata in the verifier's already isolated database."""

from contextlib import contextmanager
from threading import Event, Thread
from time import monotonic

from sqlalchemy import text

WAIT_SQL = text(
    "WITH activity AS ("
    "SELECT pid,state,wait_event_type,wait_event,pg_blocking_pids(pid) AS blockers,"
    "query_start,xact_start FROM pg_stat_activity WHERE datname=current_database() "
    "AND pid<>pg_backend_pid()) "
    "SELECT pid,state,wait_event_type,wait_event,blockers,"
    "EXTRACT(EPOCH FROM(clock_timestamp()-query_start))*1000 AS query_ms,"
    "EXTRACT(EPOCH FROM(clock_timestamp()-xact_start))*1000 AS transaction_ms "
    "FROM activity WHERE wait_event_type='Lock' OR cardinality(blockers)>0 "
    "OR pid IN (SELECT unnest(blockers) FROM activity)"
)


@contextmanager
def observe_database_waits(engine, evidence):
    stop = Event()

    def observe():
        try:
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
                c.exec_driver_sql("SET statement_timeout='1s'")
                c.exec_driver_sql("SET lock_timeout='250ms'")
                samples = 0
                while not stop.is_set() and samples < 5000:
                    rows = c.execute(WAIT_SQL).mappings().all()
                    evidence["samples"] = samples = samples + 1
                    if rows and len(evidence["waits"]) < 1000:
                        evidence["waits"].append(
                            {"at": monotonic(), "rows": [dict(row) for row in rows]}
                        )
                    stop.wait(0.05)
        except Exception as error:
            evidence["error_type"] = type(error).__name__

    evidence.update(samples=0, waits=[], error_type=None)
    thread = Thread(target=observe, name="offline-source-lock-observer", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=2)
        evidence["stopped"] = not thread.is_alive()
