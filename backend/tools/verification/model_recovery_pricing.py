"""Rolled-back fictional usage vectors exercise SC14's independent SQL arithmetic."""

from __future__ import annotations

from sqlalchemy import text

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import reviewed_usage


def verify_pricing(admin, attempt, original_policy):
    policy = ResearchCostPolicy.model_validate(
        {
            **original_policy.model_dump(mode="json"),
            "version": "synthetic-recovery-luna-pricing-v1",
            "model": "gpt-6-luna",
            "synthetic": False,
            "settlement": "openai-direct-gpt6-luna-standard-2026-09-23-v1",
            "input_ceiling": 1050000,
            "input_rate": 250,
            "cached_input_rate": 20,
            "output_rate": 750,
            "translation_output": 4096,
        }
    )
    for incoming, expected in ((100, 19850), (272000, 27209850), (272001, 54414900)):
        raw = {
            "id": "resp_synthetic_pricing",
            "model": policy.model,
            "status": "completed",
            "service_tier": "default",
            "usage": {
                "input_tokens": incoming,
                "output_tokens": 20,
                "total_tokens": incoming + 20,
                "input_tokens_details": {"cached_tokens": 10, "cache_write_tokens": 30},
                "output_tokens_details": {"reasoning_tokens": 12},
            },
        }
        evidence = reviewed_usage(
            policy,
            "translation",
            raw,
            request_sha256="a" * 64,
            binding_review_sha256="b" * 64,
        )
        assert evidence.amount_usd_nano == expected
        with admin.connect() as c:
            transaction = c.begin()
            reserved = policy.reserve("translation")
            c.execute(
                text(
                    "UPDATE gmi.report_translation_attempts "
                    "SET policy=CAST(:p AS jsonb),reserved_units=:r WHERE attempt_id=:a"
                ),
                dict(p=policy.model_dump_json(), r=reserved, a=attempt),
            )
            c.execute(
                text("UPDATE gmi.research_cost_control SET held_units=:r"),
                dict(r=reserved),
            )
            c.execute(
                text(
                    "UPDATE gmi.research_cost_owners SET held_units=:r "
                    "WHERE owner_user_id=(SELECT owner_user_id "
                    "FROM gmi.report_translation_attempts WHERE attempt_id=:a)"
                ),
                dict(r=reserved, a=attempt),
            )
            # Restrict the actual command to the same operator role as production.
            c.exec_driver_sql("SET LOCAL ROLE gmi_operator_runtime")
            observed = c.scalar(
                text("SELECT gmi.inspect_model_cost_recovery('translation',:a)"),
                dict(a=attempt),
            )
            receipt = c.scalar(
                text(
                    "SELECT gmi.reconcile_model_cost('translation',:a,'translation',"
                    ":h,CAST(:e AS jsonb))"
                ),
                dict(a=attempt, h=observed["sha256"], e=evidence.model_dump_json()),
            )
            assert receipt["settled_usd_nano"] == expected
            transaction.rollback()
