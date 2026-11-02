"""Read-only lock timeline for one isolated, fictional native workflow."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from threading import Event, Thread
from time import monotonic

from sqlalchemy import text

QUERY = text("""
SELECT a.pid, a.state, a.wait_event_type, a.wait_event,
       EXTRACT(EPOCH FROM clock_timestamp()-a.xact_start)::float AS transaction_seconds,
       EXTRACT(EPOCH FROM clock_timestamp()-a.query_start)::float AS query_seconds,
       a.query, pg_blocking_pids(a.pid) AS blockers
FROM pg_stat_activity a
WHERE a.datname=current_database() AND a.pid<>pg_backend_pid()
  AND (a.state<>'idle' OR cardinality(pg_blocking_pids(a.pid))>0)
""")


def command_name(query):
    found = re.search(r"(?:SELECT|CALL)\s+(gmi\.[a-z_]+)\s*\(", query, re.I)
    return found.group(1) if found else query.split(maxsplit=1)[0][:30]


@contextmanager
def observe_locks(engine, output):
    stop = Event()
    observations = []
    errors = []
    started = monotonic()

    def sample():
        try:
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
                c.exec_driver_sql("SET statement_timeout='500ms'")
                while not stop.is_set():
                    rows = list(c.execute(QUERY).mappings())
                    if any(row["blockers"] for row in rows):
                        observations.append(
                            dict(
                                elapsed=monotonic() - started,
                                sessions=[
                                    dict(
                                        **{
                                            k: v for k, v in row.items() if k != "query"
                                        },
                                        command=command_name(row["query"]),
                                    )
                                    for row in rows
                                ],
                            )
                        )
                    stop.wait(0.04)
        except Exception as error:
            errors.append(type(error).__name__)

    thread = Thread(target=sample, name="isolated-lock-observer", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=5)
        assert not thread.is_alive()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(dict(observations=observations, errors=errors), indent=2),
            encoding="utf-8",
        )
        assert errors == [], "Read-only lock observer failed."
        with engine.connect() as c:
            functions = [
                dict(row)
                for row in c.execute(
                    text(
                        "SELECT funcname,calls,total_time,self_time "
                        "FROM pg_stat_user_functions WHERE schemaname='gmi' "
                        "AND calls>0 ORDER BY self_time DESC"
                    )
                ).mappings()
            ]
        output.with_suffix(".functions.json").write_text(
            json.dumps(functions, indent=2), encoding="utf-8"
        )
