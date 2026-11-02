"""Bounded follow-up on the retained private saved-custody proof database.

Exercise actual independent commercial sources and original publication guard.
Parent rows/auth/seals remain synthetic. Full strategy command, checkpoint,
successor migration and real providers are deliberately not claimed here.
"""

# Fixed synthetic SQL, never production input.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.storage.postgresql import automatic_original_schema as original
from game_market_intel.storage.postgresql import commercial_strategy_publication as sql
from game_market_intel.storage.postgresql import gamalytic_strategy_read_schema as read
from game_market_intel.storage.postgresql import news_strategy_publication as news
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_strategy_read_postgresql import seed_case
from tools.verification.gamalytic_target_postgresql import bytea

if TYPE_CHECKING:
    from test_commercial_strategy_snapshot import commercial_case
else:
    from tests.unit.test_commercial_strategy_snapshot import commercial_case


def catalog(proof: Proof, signature: str, label: str) -> dict[str, Any]:
    observed = json.loads(
        proof.run(
            label,
            f"""
        SELECT jsonb_build_object('body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
            'owner',pg_get_userbyid(proowner),'definer',prosecdef,'config',proconfig,
            'runtime',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
            'public',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
        FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure
    """,
            role="postgres",
        )
    )
    assert isinstance(observed, dict)
    return observed


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    expected = dict(
        body_sha256=sha256(
            read.READ.split("$saved_commercial_read$")[1].encode()
        ).hexdigest(),
        owner="gmi_auth_function_owner",
        definer=True,
        config=["search_path=pg_catalog, gmi, pg_temp"],
        runtime=False,
        public=False,
    )
    assert catalog(proof, read.SIGNATURE, "independent-read-prerequisite") == expected
    guard = sql.original(news.original(original.GUARD))
    signature = "automatic_original_guard(uuid,text,uuid,text,text,jsonb,bytea)"
    proof.run(
        "install-private-publication-helpers",
        """
        CREATE TABLE gmi.automatic_strategy_originals(
            owner_user_id uuid,attempt_id uuid,run_id uuid,sha256 text,
            binding jsonb,bundle_digest text);
        ALTER TABLE gmi.automatic_strategy_originals ENABLE ROW LEVEL SECURITY;
        ALTER TABLE gmi.automatic_strategy_originals FORCE ROW LEVEL SECURITY;
        CREATE POLICY owned ON gmi.automatic_strategy_originals TO gmi_auth_function_owner
            USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid);
        GRANT SELECT ON gmi.automatic_strategy_originals TO gmi_auth_function_owner;
    """
        + sql.SOURCES
        + guard
        + f"""
        ALTER FUNCTION gmi.{sql.SIGNATURE} OWNER TO gmi_auth_function_owner;
        ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;
        REVOKE ALL ON FUNCTION gmi.{sql.SIGNATURE},gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;
    """,
        role="postgres",
    )
    cases = []
    for comparison in (False, True):
        for failure in (None, "failure"):
            with pytest.MonkeyPatch.context() as changes:
                case, _, _, saved = commercial_case(
                    changes, competition=comparison, failure=failure
                )
            seed_case(proof, case, saved)
            value = saved.model_dump(mode="json")
            stored_news = value["artifact"]["bundle"]["news"]
            prefix = f"'{case.value.owner_user_id}','{case.value.original.report_id}','{case.value.attempt_id}'"

            def sources(document: dict[str, Any]) -> str:
                return f"SELECT gmi.strategy_commercial_sources({prefix},convert_from({bytea(document)},'UTF8')::jsonb)"

            before = proof.run(
                "accounting-before",
                "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts",
                role="postgres",
            )
            result = json.loads(
                proof.run(
                    "owned-commercial-source-match", sources(stored_news), owner=1
                )
            )
            assert result == value["artifact"]["bundle"]["commercial"]
            proof.run("foreign-owner", sources(stored_news), owner=2, error="P0001")
            proof.run(
                "auth-stop",
                "SET LOCAL test.authentication='deny';" + sources(stored_news),
                owner=1,
                error="P0001",
            )
            proof.run(
                "no-runtime-grant",
                sources(stored_news),
                owner=1,
                role="gmi_authenticated_runtime",
                error="42501",
            )
            for label, path, invalid in (
                ("news-other-request", ("request_sha256",), "f" * 64),
                ("news-other-execution", ("binding", "execution_sha256"), "f" * 64),
                ("news-other-report", ("original", "report_id"), "report-ffffffffffff"),
                (
                    "news-before-commercial",
                    ("binding", "created_at"),
                    case.evidence.execution.created_at.isoformat(),
                ),
                ("news-missing-time", ("binding", "created_at"), None),
            ):
                changed = deepcopy(stored_news)
                parent = changed
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = invalid
                proof.run(label, sources(changed), owner=1, error="P0001")
            if not comparison:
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
                    "seed-original-publication",
                    f"""
                    TRUNCATE gmi.automatic_strategy_originals;
                    INSERT INTO gmi.automatic_strategy_originals VALUES(
                        '{case.value.owner_user_id}','{case.value.attempt_id}','{run}','{"a" * 64}',
                        convert_from({bytea(original_binding)},'UTF8')::jsonb,
                        encode(sha256(convert_to((convert_from({bytea(base)},'UTF8')::jsonb)::text,'UTF8')),'hex'));
                """,
                    role="postgres",
                )

                def publication(document: dict[str, Any]) -> str:
                    inputs_hex = (
                        json.dumps(
                            inputs,
                            sort_keys=True,
                            separators=(",", ":"),
                            ensure_ascii=False,
                        )
                        .encode("utf-8")
                        .hex()
                    )
                    return f"SELECT gmi.automatic_original_guard('{case.value.owner_user_id}','{case.value.original.report_id}','{run}','complete','{'a' * 64}',convert_from(decode('{inputs_hex}','hex'),'UTF8')::jsonb,{bytea(document)})"

                proof.run("v5-original-publication", publication(value), owner=1)
                for label, changed in (
                    (
                        "old-envelope-refused",
                        dict(value, schema_version="saved_strategic_research_v4"),
                    ),
                    ("changed-original-refused", deepcopy(value)),
                ):
                    if label == "changed-original-refused":
                        changed["artifact"]["bundle"]["base"]["synthetic"] = not base[
                            "synthetic"
                        ]
                    proof.run(label, publication(changed), owner=1, error="P0001")
            after = proof.run(
                "accounting-after",
                "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts",
                role="postgres",
            )
            assert before == after
            cases.append(
                dict(
                    comparisons=comparison,
                    failure=failure,
                    custody=True,
                    original_publication=not comparison,
                    accounting_unchanged=True,
                )
            )
    observed = catalog(proof, sql.SIGNATURE, "private-source-catalog")
    assert observed == dict(
        expected,
        definer=False,
        body_sha256=sha256(
            sql.SOURCES.split("$strategy_commercial$")[1].encode()
        ).hexdigest(),
    )
    return dict(
        status="passed",
        cases=cases,
        operations=len(proof.calls),
        catalog=observed,
        synthetic_prerequisites=[
            "parent rows",
            "password guard",
            "sealed phase fixtures",
        ],
        full_strategy_command_or_checkpoint_or_migration=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(
        json.dumps(dict(summary=result, calls=proof.calls), indent=2), encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
