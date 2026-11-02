"""Bounded native wrapper checks; private fixture installation, no production."""

from __future__ import annotations

import json
import re
from typing import Any

from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.storage.postgresql import event_runtime_interfaces as sql
from game_market_intel.storage.postgresql.news_outcome import RawEventPublicationCapture
from tools.verification.gamalytic_allowance_postgresql import Proof


def install(proof: Proof) -> None:
    proof.run(
        "install-runtime-event-wrappers-in-isolated-fixture",
        "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in sql.definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime;"
            for signature, _ in sql.definitions()
        ),
        role="postgres",
    )


def capture(
    proof: Proof,
    collection: NewsCollectionRun,
    bound: str,
    previous: NewsCompletionInput,
) -> NewsCompletionInput:
    command = (
        f"SELECT gmi.capture_event_publication('{collection.owner_user_id}',"
        f"'{collection.run_id}',{collection.revision},true)"
    )
    raw = proof.run(
        "runtime-mixed-capture",
        bound + command,
        owner=1,
        role="gmi_authenticated_runtime",
    )
    # This native fixture has no retained Steam content; web is the valid source.
    detached = RawEventPublicationCapture(raw.encode(), collection, (), True)
    value = detached.validate()
    completion = value.ledger.completion
    assert completion is not None
    assert completion.model_dump(exclude={"captured_at"}) == previous.model_dump(
        exclude={"captured_at"}
    )
    assert value.ledger.attempt == previous.attempt
    assert len(value.web) == 2
    for name, actor, extra, query, reason in (
        ("capture-cross-owner", 2, "", command, "capture unavailable"),
        (
            "capture-stale-lease",
            1,
            "SET LOCAL app.product_job_fence='999';",
            command,
            "execution lease unavailable",
        ),
        (
            "capture-stale-revision",
            1,
            "",
            command.replace(
                f",{collection.revision},true)", f",{collection.revision + 1},true)"
            ),
            "capture changed",
        ),
        (
            "capture-completed-models-are-not-absence",
            1,
            "",
            command.replace(",true)", ",false)"),
            "News binding parent or policy unavailable",
        ),
    ):
        proof.run(
            name,
            bound + extra + query,
            owner=actor,
            role="gmi_authenticated_runtime",
            error=reason,
        )
    return completion


def catalog(proof: Proof) -> None:
    for signature, body in sql.definitions():
        actual: dict[str, Any] = json.loads(
            proof.run(
                "runtime-catalog-" + signature.split("(")[0],
                "SELECT jsonb_build_object('body',prosrc,"
                "'owner',pg_get_userbyid(proowner),"
                "'definer',prosecdef,'config',proconfig,"
                "'runtime',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),"
                "'public',EXISTS(SELECT 1 FROM "
                "aclexplode(COALESCE(proacl,acldefault('f',proowner))) a "
                "WHERE a.grantee=0 AND a.privilege_type='EXECUTE')) "
                f"FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure",
                role="postgres",
            )
        )
        match = re.search(r"AS \$(\w+)\$(.*?)\$\1\$", body, re.S)
        assert match is not None
        assert actual == dict(
            body=match.group(2),
            owner="gmi_auth_function_owner",
            definer=True,
            config=["search_path=pg_catalog, gmi, pg_temp"],
            runtime=True,
            public=False,
        )
