"""Independent stored JSON/canonical-byte checks for the simulated SC47 worker."""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.sources.official_web_source import WebResponseObservation


def readback(admin, owner, attempt_id, fixtures, output):
    with admin.connect() as connection:
        params = dict(o=owner, a=attempt_id)
        attempt_raw = connection.scalar(
            text(
                "SELECT state FROM gmi.daily_product_attempts "
                "WHERE owner_user_id=:o AND attempt_id=:a"
            ),
            params,
        )
        web_raw = list(
            connection.scalars(
                text(
                    "SELECT record FROM gmi.official_web_collection_records "
                    "WHERE owner_user_id=:o AND attempt_id=:a "
                    "ORDER BY record#>>'{binding,request,version}'"
                ),
                params,
            )
        )
        saved = connection.execute(
            text(
                "SELECT content,sha256,seal,model_completion "
                "FROM gmi.saved_news_outcomes WHERE owner_user_id=:o AND attempt_id=:a"
            ),
            params,
        ).all()
    receipt = dict(
        attempt=attempt_raw,
        web=web_raw,
        calls=fixtures.web_calls,
        saved=[
            dict(
                content=json.loads(bytes(content)),
                sha256=digest,
                seal=seal,
                model_completion=completion,
            )
            for content, digest, seal, completion in saved
        ],
    )
    (output / "mixed-independent.json").write_text(
        json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8"
    )
    # A missing JSON value is an assertion failure, never a zero success count.
    assert attempt_raw is not None
    attempt = ProductAttempt.model_validate_json(json.dumps(attempt_raw))
    assert attempt.original is not None
    assert attempt.successful_report and attempt.held_units == 0
    assert fixtures.web_calls == [("normal", "search"), ("normal", "extract")]
    assert len(web_raw) == 2 and len(saved) == 1
    for raw in web_raw:
        row = OfficialWebCollectionRecord.model_validate_json(json.dumps(raw))
        assert row.state == "finished" and row.failure is None
        assert row.binding.context.owner_user_id == owner
        assert row.binding.context.attempt_id == attempt_id
        assert row.snapshot is not None
        if fixtures.assessed_budget:
            assert row.money is None and row.actual_usd_nano is None
            assert row.budget_assessment is not None
            assert row.assessed_usd_nano == 8_000_000
            assert row.held_usd_nano == 0
        else:
            assert row.money is not None and row.money.actual_usd_nano == 0
        expected_credits = 1
        if isinstance(row.observation, WebResponseObservation):
            invoice = fixtures.invoices[row.observation.receipt.request_id]
            expected_credits = invoice["charged_credits"]
        assert (
            row.credits is not None and row.credits.charged_credits == expected_credits
        )
    content, digest, seal, completion = saved[0]
    raw = bytes(content)
    assert hashlib.sha256(raw).hexdigest() == digest
    outcome = SavedEventOutcome.model_validate_json(raw)
    assert outcome.to_bytes() == raw
    assert outcome.context.owner_user_id == owner
    assert outcome.context.attempt_id == attempt_id
    assert outcome.original == attempt.original
    kinds = {record.version for record in outcome.artifact.records}
    assert kinds == {"retained-news-excerpt-v1", "retained-official-web-excerpt-v1"}
    assert seal["version"] == "news-journal-seal-v2"
    assert seal["outcome_sha256"] == digest
    assert len(completion["observations"]) == 2
    assert all(row["status"] == "completed" for row in completion["observations"])
    receipt["passed"] = True
    (output / "mixed-independent.json").write_text(
        json.dumps(receipt, indent=2, default=str) + "\n", encoding="utf-8"
    )
