"""Native PostgreSQL classification component; not a migration/authority proof."""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from game_market_intel.product_reading_outcome import saved_reading_outcome
from game_market_intel.storage.postgresql import (
    administration_notification_schema as predecessor,
)
from game_market_intel.storage.postgresql import (
    administration_product_outcome_schema as candidate,
)
from tests.unit.test_daily_product_usage import NOW, attempt, successful
from tests.unit.test_product_reading_outcome import saved_attempt
from tools.verification.offline_isolation import (
    build_offline_child_environment,
    installed_offline_cli_guards,
)


def literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def cases():
    unresolved = attempt()
    for stage in ("extraction", "synthesis"):
        unresolved = unresolved.dispatch(stage, NOW).settle(stage, 1, NOW)
    unresolved = (
        unresolved.dispatch("language", NOW)
        .bind_original("report-000000000001", "a" * 64, NOW)
        .fail_after_fencing(NOW + timedelta(seconds=1))
    )
    return (
        ("received", saved_attempt(False), "outputs_received"),
        ("interrupted", saved_attempt(True), "interrupted"),
        ("unknown", unresolved, "unknown"),
        (
            "reconciled",
            unresolved.reconcile("language", 2, NOW + timedelta(seconds=2)),
            "unknown",
        ),
        ("running", attempt(), None),
        ("complete", successful(attempt()), None),
        ("unsaved", attempt().fail_after_fencing(NOW + timedelta(seconds=1)), None),
    )


def verify(container: str) -> dict[str, object]:
    env = build_offline_child_environment(Path.cwd())
    inspection = subprocess.run(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .HostConfig.NetworkMode}}|{{json .Config.Image}}",
            container,
        ],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
        env=env,
    )
    labels, running, network, image = [
        json.loads(v) for v in inspection.stdout.strip().split("|")
    ]
    task = UUID(labels["gmi.task"])
    assert container == "gml-outcome-" + task.hex[:12]
    assert labels["gmi.slice"] == "product-outcome-component"
    assert running is True and network == "none" and image == "postgres:18.6"
    values = []
    expected = {}
    for name, value, outcome in cases():
        before = value.model_dump_json()
        assert (
            saved_reading_outcome(value)
            or (
                "unknown"
                if value.closed_at and value.original and not value.result
                else None
            )
        ) == outcome
        metadata: dict[str, object] = dict(
            closed=value.closed_at is not None,
            original_saved=value.original is not None,
            complete_saved=value.result is not None,
            held_units=value.held_units,
            unknown_stages=sum(
                s.state in {"uncertain", "unconfirmed"} for s in value.stages
            ),
        )
        if outcome is not None:
            metadata["reading_outcome"] = outcome
        event = "product_updated" if value.result else "product_stopped"
        if value.closed_at is None:
            event = "product_updated"
        values.append(
            "("
            + ",".join(
                (
                    literal(name),
                    literal(before) + "::jsonb",
                    literal(event),
                    literal(json.dumps(metadata)) + "::jsonb",
                )
            )
            + ")"
        )
        expected[name] = outcome
        assert value.model_dump_json() == before
    sql = (
        """
BEGIN;
CREATE SCHEMA gmi;
"""
        + predecessor.CUE
        + """
CREATE TEMP TABLE cases(name text,state jsonb,event text,facts jsonb);
INSERT INTO cases VALUES """
        + ",".join(values)
        + """;
CREATE TEMP TABLE old_cues AS
SELECT name,c.notification_key,c.kind FROM cases
CROSS JOIN LATERAL gmi.administration_notification_cues(event,facts) c;
"""
        + candidate.CUE
        + """
SELECT jsonb_build_object(
    'old_received', (SELECT jsonb_agg(notification_key ORDER BY notification_key)
        FROM old_cues WHERE name='received'),
    'outcomes', (SELECT jsonb_object_agg(name,outcome) FROM (
        SELECT name,CASE WHEN state->>'closed_at' IS NULL
            OR state->>'original' IS NULL OR state->>'result' IS NOT NULL THEN NULL
            ELSE (SELECT """
        + candidate.READING_OUTCOME
        + """
                FROM jsonb_array_elements(state->'stages') s) END outcome
        FROM cases) results),
    'cues', (SELECT jsonb_object_agg(name,items) FROM (
        SELECT name,coalesce((SELECT jsonb_agg(
            jsonb_build_array(c.notification_key,c.kind) ORDER BY c.notification_key)
            FROM gmi.administration_notification_cues(event,facts) c),'[]'::jsonb) items
        FROM cases) results));
ROLLBACK;
"""
    )
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            container,
            "psql",
            "-U",
            "postgres",
            "-d",
            "postgres",
            "-X",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
        ],
        input=sql,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        env=env,
    )
    observed = json.loads(result.stdout)
    assert observed["outcomes"] == expected, observed["outcomes"]
    assert observed["old_received"] == ["product:failure"]
    assert observed["cues"] == {
        "received": [["product:outputs-received", "outcome"]],
        "interrupted": [["product:failure", "fault"]],
        "unknown": [["product:failure", "fault"]],
        "reconciled": [["product:failure", "fault"]],
        "running": [],
        "complete": [["product:complete", "outcome"]],
        "unsaved": [["product:failure", "fault"]],
    }, observed["cues"]
    return dict(
        native_postgresql_classification=True,
        stage_cases=observed["outcomes"],
        received_previous_false_fault_reproduced=True,
        notification_cues=observed["cues"],
        full_migration_and_authority_verified=False,
        trigger_and_historical_correction_verified=False,
        live_provider_calls=0,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with installed_offline_cli_guards():
        result = verify(args.container)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
