"""Task-PG proof of forward upgrade and explicit operator-only new attempts."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.visual_catalog import admit_visual_catalog
from game_market_intel.storage.postgresql.visual_retry_schema import (
    upgrade_visual_retry_schema,
)
from game_market_intel.storage.postgresql.visual_schema import _install_visual_schema_v1


def verify_upgrade(resources, migration):
    admin, runtime, _, _, _, _, owners = resources
    now = datetime.now(UTC).replace(microsecond=0)
    document = dict(
        version="saved-report-visual-v1",
        admission_id=str(uuid4()),
        owner_user_id=str(owners[0]),
        report_id="report-111111111111",
        canonical_sha256="a" * 64,
        game_id=14593,
        starts_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        ends_at=(now + timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        web_preparations=1,
        pdf_preparations=1,
        bytes_per_preparation=8388608,
        delivery="private-owner",
        use_basis="synthetic:explicit-retry-only",
    )

    def configure(engine, action, value):
        with engine.begin() as c:
            return c.scalar(
                text("SELECT gmi.configure_saved_report_visual(:a,CAST(:d AS jsonb))"),
                dict(a=action, d=json.dumps(value)),
            )

    def snapshot():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT admission_id,configuration,claims,closed "
                    "FROM gmi.saved_report_visual_admissions ORDER BY admission_id"
                )
            ).all()

    with migration.begin() as c:
        _install_visual_schema_v1(c)
    from tools.verification.saved_visual_compatibility_cases import verify_legacy_entry

    asyncio.run(verify_legacy_entry(resources, document))
    assert configure(runtime.operator_engine, "adopt", document)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.saved_report_visual_admissions "
                "SET claims=CAST(:proof AS jsonb) WHERE admission_id=CAST(:id AS uuid)"
            ),
            {
                "proof": json.dumps({"web": {"claim": str(uuid4())}}),
                "id": document["admission_id"],
            },
        )
    before = snapshot()
    try:
        with migration.begin() as c:
            upgrade_visual_retry_schema(c)
    except ValueError as error:
        assert str(error) == "Close every prior visual admission before upgrading."
    else:
        raise AssertionError("Open admission must block upgrade")
    assert snapshot() == before
    assert configure(
        runtime.operator_engine, "close", {"admission_id": document["admission_id"]}
    )
    before = snapshot()
    with migration.begin() as c:
        upgrade_visual_retry_schema(c)
        admit_visual_catalog(c)
    assert snapshot() == before
    try:
        with migration.begin() as c:
            upgrade_visual_retry_schema(c)
    except ValueError as error:
        assert str(error) == "Visual retry requires the exact legacy catalog."
    else:
        raise AssertionError("Upgrade cannot silently replay")

    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
    ):
        try:
            configure(engine, "adopt", document | {"admission_id": str(uuid4())})
        except DBAPIError as error:
            assert error.orig.sqlstate == "42501"
        else:
            raise AssertionError("Application principal must not adopt")

    def adopt_once(value):
        try:
            return bool(configure(runtime.operator_engine, "adopt", value))
        except DBAPIError as error:
            assert error.orig.sqlstate == "23505"
            return False

    candidates = [document | {"admission_id": str(uuid4())} for _ in range(2)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(adopt_once, candidates))
    assert sorted(outcomes) == [False, True]
    assert not adopt_once(document)  # The closed ID never reopens.
    rows = snapshot()
    assert len(rows) == 2 and before[0] in rows
    winner = candidates[outcomes.index(True)]
    assert configure(
        runtime.operator_engine, "close", {"admission_id": winner["admission_id"]}
    )
    assert len(snapshot()) == 2 and all(row.closed for row in snapshot())
    print(
        "Exact upgrade, preserved claims, operator-only retry, concurrent cap PASS",
        flush=True,
    )
