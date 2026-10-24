"""Synthetic projection persistence through restricted SQL, without providers."""

import json
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_model_input import prepare_news_model_input
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.sources.steam_news import project_steam_news
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)
from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied
from tools.verification.product_job_execution_cases import LEASE

PUBLISH = text(
    "SELECT gmi.publish_news_projection(:owner,:run,:hash,:revision,0,:payload)"
)
READ = text("SELECT gmi.read_news_projection(:owner,:report,:run,0)")
RETAIN = text("SELECT gmi.retain_news_projection(:source,:snapshot,:stamp)")


def sample(source, now, *, empty=False):
    rows = (
        []
        if empty
        else [
            dict(
                appid=source.request.steam_app_id,
                gid=str(100 + i),
                title="Allowed title" if i == 0 else "WITHHELD TITLE",
                url="https://example.com/news",
                author="",
                contents="Allowed excerpt" if i == 0 else "WITHHELD PROSE",
                date=int((source.request.window_end - timedelta(days=1)).timestamp()),
                is_external_url=True,
                feedname=source.feed_names[0] if i == 0 else "unpermitted",
                feedlabel="Allowed label" if i == 0 else "WITHHELD LABEL",
            )
            for i in range(2)
        ]
    )
    body = json.dumps(
        dict(appnews=dict(appid=source.request.steam_app_id, newsitems=rows))
    ).encode()
    return project_steam_news(body, source.request, now)


def verify(c, p, binding, command, action, captured, checkpoint):
    source = binding.plan.sources[0]
    now = c.scalar(text("SELECT clock_timestamp()"))
    quote = ProductJobQuote.model_validate_json(
        bytes(
            c.scalar(
                text(
                    "SELECT quote_content FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                p,
            )
        )
    )
    assert quote.sha256 == checkpoint.quote_sha256
    snapshot = sample(source, now)
    expected = RetainedNewsProjection.capture(source, snapshot, now=now)
    parity = dict(
        source=json.dumps(source.model_dump(mode="json")),
        snapshot=json.dumps(snapshot.model_dump(mode="json")),
        stamp=now,
    )
    raw = c.scalar(RETAIN, parity)
    assert RetainedNewsProjection.model_validate_json(json.dumps(raw)) == expected
    assert "WITHHELD" not in json.dumps(raw) and len(raw["withheld"]) == 1
    invalid = snapshot.model_dump(mode="json")
    invalid["items"][1]["ordinal"] = 0
    denied(c, RETAIN, parity | dict(snapshot=json.dumps(invalid)), "provenance differs")
    invalid = snapshot.model_dump(mode="json")
    invalid["items"][0]["excerpt"] = "altered"
    denied(c, RETAIN, parity | dict(snapshot=json.dumps(invalid)), "provenance differs")
    invalid = snapshot.model_dump(mode="json")
    invalid["items"][1]["unapproved_extra"] = "must not persist"
    denied(c, RETAIN, parity | dict(snapshot=json.dumps(invalid)), "item unavailable")
    invalid = snapshot.model_dump(mode="json")
    invalid["items"][0]["ordinal"] = "0"
    denied(c, RETAIN, parity | dict(snapshot=json.dumps(invalid)), "item unavailable")
    empty = sample(source, now, empty=True)
    assert (
        c.scalar(RETAIN, parity | dict(snapshot=empty.model_dump_json()))["items"] == []
    )
    accounting = c.execute(ACCOUNTING, p).one()
    with c.begin_nested() as scope:
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        c.execute(command, action)
        payload = json.dumps(
            dict(
                status_code=200,
                received_bytes=snapshot.response_bytes,
                body_complete=True,
                elapsed_ms=8,
            )
        ).encode()
        c.execute(command, action | dict(revision=2, action="return", payload=payload))
        published = action | dict(revision=3, payload=canonical(snapshot))
        denied(c, PUBLISH, published, "closed or unresolved")
        prior = c.scalar(command, action | dict(revision=3, action="settle"))
        published["revision"] = 4
        denied(c, PUBLISH, published | dict(owner=uuid4()), "publication unavailable")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                denied(c, PUBLISH, published, "execution lease")
                stale.rollback()
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            denied(c, PUBLISH, published, "policy unavailable")
            revoked.rollback()
        with c.begin_nested() as late:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql(
                "ALTER TABLE gmi.news_collection_events ADD CONSTRAINT "
                "test_projection_failure CHECK(action<>'projection')"
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            with c.begin_nested() as refused:
                try:
                    c.execute(PUBLISH, published)
                except DBAPIError as error:
                    assert error.orig.sqlstate == "23514"
                    assert error.orig.diag.constraint_name == "test_projection_failure"
                else:
                    raise AssertionError("Expected injected projection event failure.")
                refused.rollback()
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert (
                c.scalar(
                    text(
                        "SELECT revision FROM gmi.news_collection_runs "
                        "WHERE run_id=:run"
                    ),
                    action,
                )
                == 4
            )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.news_collection_projections "
                        "WHERE run_id=:run"
                    ),
                    action,
                )
                == 0
            )
            late.rollback()
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        result = c.scalar(PUBLISH, published)
        assert result["revision"] == 5 and result["state"] == "collecting"
        old = NewsCollectionRun.model_validate_json(json.dumps(prior))
        new = NewsCollectionRun.model_validate_json(json.dumps(result))
        assert new.collection_receipts[0] == expected.classify(
            old.collection_receipts[0], source, now=new.updated_at
        )
        assert c.scalar(PUBLISH, published) == result
        read_args = dict(
            owner=p["owner"], report=binding.original.report_id, run=action["run"]
        )
        assert bytes(c.scalar(READ, read_args)) == canonical(expected)
        denied(c, READ, read_args | dict(owner=uuid4()), "read unavailable")
        invalid = snapshot.model_dump(mode="json")
        invalid["response_sha256"] = "0" * 64
        denied(
            c,
            PUBLISH,
            published | dict(payload=canonical_dict(invalid)),
            "replay differs",
        )
        result = c.scalar(
            command, action | dict(revision=5, action="close", index=None)
        )
        assert result["state"] == "known"
        assert bytes(c.scalar(READ, read_args)) == canonical(expected)
        known = NewsCollectionRun.model_validate_json(json.dumps(result))
        with Session(bind=c, join_transaction_mode="create_savepoint") as session:
            repo = PostgresqlNewsProjectionRepository(session, p["owner"], lambda: None)
            retained = repo.capture_known(known)
            assert retained == (expected,)
            session.commit()  # Release this read-only savepoint, not the outer test.
        prepared = prepare_news_model_input(
            captured,
            binding.plan.context,
            captured.execution.policy,
            quote,
            checkpoint,
            known,
            retained,
            now=c.scalar(text("SELECT clock_timestamp()")),
        )
        assert prepared.absence is None and len(prepared.records) == 1
        stamp = c.scalar(text("SELECT clock_timestamp()"))
        prepared.require_model_wait(stamp)
        model = prepared.model_binding(uuid4(), now=stamp)
        assert model.context == binding.plan.context
        assert model.execution_sha256 == binding.plan.sha256
        assert model.deadline_at < binding.plan.deadline_at
        assert prepared.records[0].item.excerpt == "Allowed excerpt"
        assert "WITHHELD" not in prepared.records[0].model_dump_json()
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        from tools.verification.c_news_model_queue_cases import (
            verify as model_queue_cases,
        )

        queue_results = model_queue_cases(c, p, prepared)
        assert c.execute(ACCOUNTING, p).one() == accounting
        denied(
            c,
            text("SELECT gmi.publish_news_absence(:owner,:run,:revision,:payload)"),
            published
            | dict(
                revision=result["revision"],
                payload=json.dumps(
                    {"completed_at": known.closed_at.isoformat().replace("+00:00", "Z")}
                ).encode(),
            ),
            "zero-evidence custody",
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.news_collection_projections "
                    "WHERE run_id=:run"
                ),
                action,
            )
            == 1
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.news_collection_events "
                    "WHERE run_id=:run AND action='projection'"
                ),
                action,
            )
            == 1
        )
        assert c.execute(ACCOUNTING, p).one() == accounting
        with c.begin_nested() as stopped:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            assert bytes(c.scalar(READ, read_args)) == canonical(expected)
            with Session(bind=c, join_transaction_mode="create_savepoint") as session:
                repo = PostgresqlNewsProjectionRepository(
                    session, p["owner"], lambda: None
                )
                assert repo.capture_known(known) == (expected,)
                session.commit()
            stopped.rollback()
        scope.rollback()
    return [
        *queue_results,
        "projection SQL/Python parity; all ordinals retained without unpermitted prose",
        "settled publication, exact replay and owned read preserve accounting",
        "foreign owner, stale lease/fence, revoked policy and changed replay rejected",
        "known collection remains readable; projection publication creates one event",
        "late failure rolls back projection/journal; stopped policy retains reads",
        "complete known-journal adapter capture before/after stopped policy",
        "saved C input retains exact permitted records without dispatch or fee changes",
    ]


def canonical_dict(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
