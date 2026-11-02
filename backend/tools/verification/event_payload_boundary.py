"""Installed v1/v2 byte gates; synthetic boundaries, not model quality proof."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.saved_events import MAX_SAVED_EVENTS_BYTES


def verify(connection: Connection) -> dict[str, object]:
    """Read the actual check and call both public routers without any valid job.

    Boundary strings are deliberate transport probes, not valid report samples.
    Each expected refusal rolls back its savepoint; no result or fee is created.
    """
    observed = connection.scalar(
        text(
            "SELECT pg_get_expr(conbin,conrelid) FROM pg_constraint "
            "WHERE conrelid='gmi.saved_news_outcomes'::regclass "
            "AND conname='saved_news_outcomes_content_check'"
        )
    )
    assert isinstance(observed, str)
    sizes = (
        0,
        1,
        1_048_576,
        1_048_577,
        MAX_SAVED_EVENTS_BYTES,
        MAX_SAVED_EVENTS_BYTES + 1,
    )
    seals = (None, "legacy", "news-journal-seal-v2", "event-absence-seal-v1")
    storage_cases = []
    for seal_version in seals:
        limit = MAX_SAVED_EVENTS_BYTES if seal_version in seals[2:] else 1_048_576
        for size in sizes:
            actual = connection.scalar(
                text(
                    "SELECT (" + observed + ") IS TRUE FROM "
                    "(SELECT convert_to(repeat('x',:size),'UTF8') AS content,"
                    "jsonb_build_object('version',CAST(:version AS text)) AS seal) s"
                ),
                {"size": size, "version": seal_version},
            )
            assert actual is (0 < size <= limit), (seal_version, size, actual)
            storage_cases.append([seal_version, size, actual])
    owner = str(UUID(int=700_001))
    routers = (
        ("publish_reviewed_news", "Reviewed news"),
        ("publish_news_absence", "News absence"),
    )
    routes = []
    for function, legacy_prefix in routers:
        for version, size in (
            (1, 1_048_577),
            (2, 1_048_577),
            (2, MAX_SAVED_EVENTS_BYTES),
            (2, MAX_SAVED_EVENTS_BYTES + 1),
        ):
            document = '{"schema_version":"saved-news-outcome-v' + str(version) + '"}'
            payload = (document + " " * (size - len(document))).encode()
            expected = (
                "Event publication payload unavailable."
                if size > MAX_SAVED_EVENTS_BYTES
                else legacy_prefix + " publication unavailable."
                if version == 1
                else ("Reviewed news" if function == routers[0][0] else "Mixed absence")
                + " execution unavailable."
            )
            transaction = connection.begin_nested()
            try:
                connection.execute(
                    text("SELECT set_config('app.current_user_id',:owner,true)"),
                    {"owner": owner},
                )
                try:
                    connection.execute(
                        text(f"SELECT gmi.{function}(:owner,:run,0,:payload)"),
                        {
                            "owner": UUID(owner),
                            "run": UUID(int=700_002),
                            "payload": payload,
                        },
                    )
                except DBAPIError as error:
                    assert getattr(error.orig, "sqlstate", None) == "P0001"
                    assert expected in str(error.orig), str(error.orig)
                else:
                    raise AssertionError("Missing execution authority was admitted.")
            finally:
                transaction.rollback()
            routes.append([function, version, size, expected])
    return {
        "storage_cases": storage_cases,
        "publication_routes": routes,
        "saved_report_or_fee_created": False,
        "scope": "installed byte gates only; not token reachability or full save",
    }
