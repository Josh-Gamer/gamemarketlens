"""Networkless successor proof: real saved-commercial read and original guard.

Synthetic parent rows and authentication prerequisite are explicit. This does
not exercise strategy_command, its checkpoint, full B handoff or installation.
"""

# Fixed synthetic SQL, never credentials or production inputs.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest

from game_market_intel.research_reports.saved_event_view import SavedEventView
from game_market_intel.research_reports.strategy_capacity import (
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.storage.postgresql import automatic_original_schema as original
from game_market_intel.storage.postgresql import (
    commercial_strategy_publication as commercial,
)
from game_market_intel.storage.postgresql import event_strategy_publication as sql
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as seal
from game_market_intel.storage.postgresql import gamalytic_phase_schema as phase
from game_market_intel.storage.postgresql import (
    gamalytic_strategy_read_schema as reader,
)
from game_market_intel.storage.postgresql import news_strategy_publication as news
from game_market_intel.storage.postgresql import (
    official_web_commercial_access as access,
)
from tools.verification.commercial_strategy_publication_postgresql import catalog
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_comparison_owned_postgresql import TABLES
from tools.verification.gamalytic_input_postgresql import install as install_parents
from tools.verification.gamalytic_strategy_read_postgresql import seed_case
from tools.verification.gamalytic_target_postgresql import bytea
from tools.verification.official_web_admission_postgresql import (
    definitions as admission_definitions,
)

if TYPE_CHECKING:
    from test_commercial_strategy_snapshot import commercial_case
    from test_strategy_mixed_events import execution_plan, full_policy, saved_case
else:
    from tests.unit.test_commercial_strategy_snapshot import commercial_case
    from tests.unit.test_strategy_mixed_events import (
        execution_plan,
        full_policy,
        saved_case,
    )

ORIGINAL_SIGNATURE = "automatic_original_guard(uuid,text,uuid,text,text,jsonb,bytea)"


def definitions() -> tuple[tuple[str, str], ...]:
    prerequisites = tuple(
        (signature, body)
        for signature, body in admission_definitions()
        if signature
        in {
            "automatic_product_seconds(jsonb)",
            "official_web_reservation_risk(jsonb)",
        }
    )
    assert len(prerequisites) == 2
    return (
        *prerequisites,
        (seal.READ_SIGNATURE, seal.READ),
        (reader.SIGNATURE, access.strategy(reader.READ)),
        (commercial.SIGNATURE, sql.sources(commercial.SOURCES)),
        (
            ORIGINAL_SIGNATURE,
            sql.original(commercial.original(news.original(original.GUARD))),
        ),
    )


def install(proof: Proof) -> None:
    proof.check_container()
    install_parents(proof)
    proof.run(
        "private-strategy-publication-tables",
        ";".join(
            f"CREATE TABLE gmi.{table}({TABLES[table]})"
            for table in ("automatic_reports", "automatic_report_artifacts")
        )
        + ";"
        + phase.DDL
        + seal.DDL
        + """
        CREATE TABLE gmi.automatic_strategy_originals(
            owner_user_id uuid,attempt_id uuid,run_id uuid,sha256 text,
            binding jsonb,bundle_digest text);
        """
        + "".join(body for _, body in definitions()),
        role="postgres",
    )
    statements: list[str] = []
    for table in (
        "automatic_reports",
        "automatic_report_artifacts",
        "gamalytic_collection_phases",
        "automatic_strategy_originals",
    ):
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"CREATE POLICY owned ON gmi.{table} TO gmi_auth_function_owner "
                "USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)",
                f"GRANT SELECT ON gmi.{table} TO gmi_auth_function_owner",
            )
        )
    for signature, _ in definitions():
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime",
            )
        )
    proof.run(
        "private-strategy-publication-ownership", ";".join(statements), role="postgres"
    )


def mixed_case(mode: str, *, expanded: bool = False) -> Any:
    def policy(**options: Any) -> Any:
        base = full_policy(**options)
        if not expanded:
            return base
        value = base.model_dump()
        value["strategy_cost"].update(
            version=C_SYNTHETIC_COST_VERSION, request_bytes=C_WIRE_BYTES
        )
        return type(base).model_validate(value)

    with patch("tests.unit.test_strategy_mixed_events.full_policy", policy):
        canonical, capture, receipt, saved, _ = saved_case(mode)
        execution = execution_plan()
    assert (execution.model_plan.version == "strategic-plan-v4") is expanded
    binding = SavedEventView(saved.artifact.bundle.news).binding
    return (
        SimpleNamespace(
            canonical=canonical,
            value=SimpleNamespace(
                owner_user_id=capture.news.owner,
                attempt_id=capture.news.context.attempt_id,
                original=binding.original,
            ),
            evidence=SimpleNamespace(execution=execution, after=capture.news.attempt),
        ),
        saved,
    )


def verify_case(proof: Proof, case: Any, saved: Any, *, label: str) -> dict[str, Any]:
    seed_case(proof, case, saved)
    value = saved.model_dump(mode="json")
    stored_news = value["artifact"]["bundle"]["news"]
    mixed = case.evidence.execution.version == "automatic-research-plan-v7"
    prefix = f"'{case.value.owner_user_id}','{case.value.original.report_id}','{case.value.attempt_id}'"

    def sources(document: dict[str, Any]) -> str:
        return f"SELECT gmi.strategy_commercial_sources({prefix},convert_from({bytea(document)},'UTF8')::jsonb)"

    accounting = (
        "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts"
    )
    before = proof.run(label + "-accounting-before", accounting, role="postgres")
    result = json.loads(
        proof.run(label + "-independent-sources", sources(stored_news), owner=1)
    )
    assert result == value["artifact"]["bundle"]["commercial"]
    proof.run(label + "-foreign-owner", sources(stored_news), owner=2, error="P0001")
    proof.run(
        label + "-auth",
        "SET LOCAL test.authentication='deny';" + sources(stored_news),
        owner=1,
        error="P0001",
    )
    proof.run(
        label + "-no-runtime-grant",
        sources(stored_news),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    context_path = ("collection",) if mixed else ()
    for name, path, invalid in (
        ("request", context_path + ("request_sha256",), "f" * 64),
        ("execution", context_path + ("binding", "execution_sha256"), "f" * 64),
        (
            "report",
            context_path
            + (
                ("binding", "original", "report_id")
                if mixed
                else ("original", "report_id")
            ),
            "report-ffffffffffff",
        ),
        ("missing-time", context_path + ("binding", "created_at"), None),
        (
            "before-commercial",
            context_path + ("binding", "created_at"),
            "2000-01-01T00:00:00Z",
        ),
        *(
            (
                ("unknown-kind", ("kind",), "pending"),
                ("old-envelope", ("schema_version",), "saved-news-outcome-v1"),
                ("missing-context", ("collection",), None),
            )
            if mixed
            else ()
        ),
    ):
        changed = deepcopy(stored_news)
        parent = changed
        for key in path[:-1]:
            parent = parent[key]
        parent[path[-1]] = invalid
        proof.run(label + "-" + name, sources(changed), owner=1, error="P0001")
    base = value["artifact"]["bundle"]["base"]
    original_binding = dict(
        original_report_id=case.value.original.report_id,
        original_sha256=case.value.original.content_sha256,
    )
    inputs = [
        dict(
            report_id=case.value.original.report_id,
            original_sha256=case.value.original.content_sha256,
        )
    ]
    run = identity(701)
    proof.run(
        label + "-seed-original",
        f"""
        TRUNCATE gmi.automatic_strategy_originals;
        INSERT INTO gmi.automatic_strategy_originals VALUES(
            '{case.value.owner_user_id}','{case.value.attempt_id}','{run}','{"a" * 64}',
            convert_from({bytea(original_binding)},'UTF8')::jsonb,
            encode(sha256(convert_to((convert_from({bytea(base)},'UTF8')::jsonb)::text,'UTF8')),'hex'));
        """,
        role="postgres",
    )

    inputs_hex = json.dumps(inputs, sort_keys=True).encode("utf-8").hex()

    def publication(payload: str) -> str:
        return f"SELECT gmi.automatic_original_guard('{case.value.owner_user_id}','{case.value.original.report_id}','{run}','complete','{'a' * 64}',convert_from(decode('{inputs_hex}','hex'),'UTF8')::jsonb,{payload})"

    proof.run(label + "-original", publication(bytea(value)), owner=1)
    changed = deepcopy(value)
    changed["artifact"]["bundle"]["base"]["synthetic"] = not base["synthetic"]
    proof.run(
        label + "-changed-base", publication(bytea(changed)), owner=1, error="P0001"
    )
    for wrong in (
        "saved_strategic_research_v4",
        "saved_strategic_research_v5" if mixed else "saved_strategic_research_v6",
    ):
        proof.run(
            label + "-" + wrong,
            publication(bytea(dict(value, schema_version=wrong))),
            owner=1,
            error="P0001",
        )
    if label in {"mixed", "mixed-expanded", "legacy-v6"}:
        # Valid JSON whitespace tests the guard's ceiling without altering facts.
        payload = f"{bytea(value)}||convert_to(repeat(' ',1048577-octet_length({bytea(value)})),'UTF8')"
        proof.run(
            label + "-above-legacy-byte-limit",
            publication(payload),
            owner=1,
            error=None if label == "mixed-expanded" else "P0001",
        )
        payload = f"{bytea(value)}||convert_to(repeat(' ',8388609-octet_length({bytea(value)})),'UTF8')"
        proof.run(
            label + "-above-mixed-byte-limit",
            publication(payload),
            owner=1,
            error="P0001",
        )
    after = proof.run(label + "-accounting-after", accounting, role="postgres")
    assert before == after
    return dict(
        case=label,
        independent_sources=True,
        original_guard=True,
        accounting_unchanged=True,
    )


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    cases = []
    for mode in ("mixed", "web", "gap", "absence"):
        case, saved = mixed_case(mode)
        cases.append(verify_case(proof, case, saved, label=mode))
    case, saved = mixed_case("mixed", expanded=True)
    cases.append(verify_case(proof, case, saved, label="mixed-expanded"))
    with pytest.MonkeyPatch.context() as changes:
        case, _, _, saved = commercial_case(changes)
    cases.append(verify_case(proof, case, saved, label="legacy-v6"))
    catalogs = []
    for signature, body in definitions():
        actual = catalog(proof, signature, "catalog-" + signature.split("(")[0])
        assert actual["owner"] == "gmi_auth_function_owner"
        assert actual["runtime"] is False and actual["public"] is False
        assert actual["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
        # Compare body against the exact definition that was installed.
        delimiter = body[body.index(" AS $") + 4 :].split("$", 2)
        tag = "$" + delimiter[1] + "$"
        assert actual["body_sha256"] == sha256(body.split(tag)[1].encode()).hexdigest()
        assert actual["definer"] == ("SECURITY DEFINER" in body)
        catalogs.append(dict(signature=signature, **actual))
    return dict(
        status="passed",
        cases=cases,
        catalogs=catalogs,
        operations=len(proof.calls),
        full_strategy_command_checkpoint_or_migration=False,
        prerequisites="synthetic parent rows, authentication and sealed commercial fixtures",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    proof = Proof(args.container, args.output / "progress.json")
    try:
        result = verify(proof)
        (args.output / "summary.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(json.dumps(result))
        return 0
    finally:
        (args.output / "calls.json").write_text(
            json.dumps(proof.calls, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    raise SystemExit(main())
