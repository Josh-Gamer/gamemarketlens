"""SC53 normal worker, deferred accounting and saved named event custody.

Only fictional source/model transports are replaced. Permission, model admission,
SQL execution, fee capture, completion and saved reopening use production paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from game_market_intel.research_reports.saved_events import SavedEventOutcome
from tools.verification.c_product_pipeline_fixture import NewsWire
from tools.verification.commercial_product_pipeline import save
from tools.verification.official_web_wait_pipeline import workflow as wait_workflow
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database
from tools.verification.report_translation_execution_cases import Wire as LanguageWire
from tools.verification.strategy_wire import word


class SemanticWire(NewsWire):
    named_requests = []

    def create(self, **request):
        name = request["text"]["format"]["name"]
        if name in {"NewsEventDraft", "NewsSemanticReview"}:
            payload = json.loads(request["input"])
            assert payload["version"] == "news-event-input-v3"
            names = payload["subjects"]
            assert len(names) == 2 and len({row["subject_id"] for row in names}) == 2
            assert {row["subject_id"] for row in names} == {
                row["evidence"]["subject_id"] for row in payload["records"]
            }
            assert all(row["name"].strip() for row in names)
            self.named_requests.append(dict(role=name, subjects=names))
        if name != "NewsSemanticReview":
            return super().create(**request)
        self.observations.append(name)
        self.requests.append(request)
        self._assert_database_available()
        assert request["store"] and request["background"]
        assert request["tools"] == [] and request["tool_choice"] == "none"
        wording = word("Retained update.", "已保存动态。", "已保存動態。")
        parsed = dict(
            version="news-semantic-review-v1",
            decisions=[
                dict(
                    event_id=event["event_id"],
                    status="limited",
                    reason=wording,
                    checked_record_sha256=payload["required_event_records"][
                        event["event_id"]
                    ],
                    subject_relevance="supported",
                    relation_support="not_applicable",
                    standalone_supported=True,
                )
                for event in payload["draft"]["events"]
            ],
            checked_record_sha256=[
                row["evidence"]["original_sha256"] for row in payload["records"]
            ],
            coverage="complete_for_retained_input",
            omitted_record_sha256=[],
            limitations=wording,
        )
        response = LanguageWire(self.admin).response_content(
            {**request, "input": '{"translation_units":[]}'}
        )
        response["output"][0]["content"][0]["text"] = json.dumps(parsed)
        operation = request["metadata"]["gml_operation_id"].replace("-", "")
        response["id"] = "resp_" + operation + "_" + name
        response["metadata"] = request["metadata"]
        return response


def workflow(resources, output):
    SemanticWire.named_requests = []
    with patch("tools.verification.commercial_product_pipeline.NewsWire", SemanticWire):
        wait_workflow(
            resources,
            output,
            wait_verification=True,
            news_recovery=True,
            strategic_wait=True,
            event_semantics=True,
        )
    calls = SemanticWire.named_requests
    assert [row["role"] for row in calls] == ["NewsEventDraft", "NewsSemanticReview"]
    assert calls[0]["subjects"] == calls[1]["subjects"]
    independent = json.loads((output / "mixed-independent.json").read_text("utf-8"))
    stored = independent["saved"][0]
    value = SavedEventOutcome.model_validate_json(json.dumps(stored["content"]))
    assert hashlib.sha256(value.to_bytes()).hexdigest() == stored["sha256"]
    assert value.model.version == "news-model-binding-v3"
    assert value.artifact.schema_version == "news-event-artifact-v3"
    assert [row.model_dump(mode="json") for row in value.model.subjects] == (
        calls[0]["subjects"]
    )
    assert value.artifact.subjects == value.model.subjects
    assert value.artifact.publication_candidates == value.artifact.reviewable_events
    assert len(stored["model_completion"]["observations"]) == 2
    save(output, "semantic-role-inputs.json", calls)
    save(
        output,
        "semantic-workflow-result.json",
        dict(
            passed=True,
            schema="gml-security-v53-event-semantics",
            named_subjects=len(value.model.subjects),
            exact_named_input_both_roles=True,
            native_reservation_completion_publication_reopen=True,
            deferred_accounting_and_original_clock=True,
            complete_count_and_fee_isolation=True,
            calls=2,
            live_calls=0,
            production_changes=0,
            semantic_exclusion="separate paired proof required",
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--interrupted-review", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.event_semantic_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                *(["--interrupted-review"] if args.interrupted_review else []),
                "--child",
            ],
            cwd=root,
            env=build_offline_child_environment(root),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, root)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        if args.interrupted_review:
            from tools.verification import interrupted_language_pipeline

            interrupted_language_pipeline.workflow(resources, args.output)
        else:
            workflow(resources, args.output)


if __name__ == "__main__":
    main()
