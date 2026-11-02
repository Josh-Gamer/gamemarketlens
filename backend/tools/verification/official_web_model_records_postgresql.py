"""Native read-only webpage evidence proof over committed journals and fees.

Actual journal/product/receipt commands run; parent plans and grants are synthetic.
This is not current-session model admission, the complete worker or publication.
No external requests, model calls or production connection strings are used.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.event_model_input import _content_seal
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
    WebPagePermission,
)
from game_market_intel.research_reports.official_web_evidence import (
    retained_official_web_excerpts,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_projection import (
    WebSearchSnapshot,
    project_web_extract,
    project_web_search,
)
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import news_binding_values as values
from game_market_intel.storage.postgresql import official_web_model_records as sql
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded
from tools.verification.official_web_collection_postgresql import byte_sql, parse
from tools.verification.official_web_money_recovery_postgresql import (
    readback,
    retain_sql,
)
from tools.verification.official_web_product_postgresql import seed, statement
from tools.verification.official_web_resume_postgresql import install as base_install

# Only synthetic fixture SQL. All mutations in adversarial cases roll back.
# ruff: noqa: E501


class Fixture:
    def __init__(self, proof: Proof, number: int) -> None:
        self.proof = proof
        self.number = number
        self.attempt, self.journal = seed(proof, number)
        self.revision = 1
        self.records: list[OfficialWebCollectionRecord] = []

    def advance(self, record: OfficialWebCollectionRecord, action: str) -> None:
        query, after = statement(self.attempt, self.revision, record, action)
        result = self.proof.run(
            f"owner{self.number}-{action}", query, owner=self.number
        )
        assert parse(result) == record
        self.attempt, self.journal, self.revision = after, record, self.revision + 1

    def settle(self) -> None:
        stamp = datetime.now(UTC)
        evidence = WebMoneyEvidence(
            binding_sha256=self.journal.binding.sha256,
            evidence_sha256="e" * 64,
            actual_usd_nano=7,
            verified_at=stamp,
        )
        self.proof.run(
            "retain-verified-money",
            retain_sql(self.journal, evidence),
            owner=self.number,
        )
        self.advance(self.journal.verify_money(evidence, stamp), "money")

    def query(self) -> str:
        return (
            "SELECT encode(gmi.read_official_web_event_input_internal("
            f"'{self.attempt.owner_user_id}','{self.attempt.attempt_id}'),'hex')"
        )

    def read(self, name: str) -> dict[str, Any]:
        raw = self.proof.run(name, self.query(), owner=self.number)
        result: dict[str, Any] = json.loads(bytes.fromhex(raw))
        return result

    def expected(self) -> dict[str, Any]:
        records = [
            row.model_dump(mode="json")
            for journal in self.records
            if journal.snapshot is not None
            and journal.binding.request.version == "official-web-extract-v1"
            for row in retained_official_web_excerpts(journal, now=datetime.now(UTC))
            if row.use.model_text
        ]
        return dict(
            records=sorted(records, key=fingerprint),
            collection_sha256=sorted(_content_seal(row) for row in self.records),
        )

    def observed(self, body: bytes) -> None:
        self.advance(
            self.journal.observe(
                WebObservation(
                    status_code=200,
                    received_bytes=len(body),
                    body_complete=True,
                    elapsed_ms=1,
                ),
                datetime.now(UTC),
            ),
            "observe",
        )

    def collect(self) -> None:
        self.advance(self.journal, "register")
        self.advance(self.journal.dispatch(datetime.now(UTC)), "dispatch")
        request = self.journal.binding.request
        assert isinstance(request, OfficialWebSearch)
        body = encoded(
            dict(
                query=request.query,
                results=[
                    dict(
                        url=f"https://studio.example.com/news/{i}",
                        title=f"Unverified title {i}",
                    )
                    for i in range(3)
                ],
            )
        ).encode()
        self.observed(body)
        snapshot = project_web_search(body, request, datetime.now(UTC))
        self.advance(self.journal.project(snapshot, datetime.now(UTC)), "project")
        self.settle()
        self.records.append(self.journal)
        assert isinstance(snapshot, WebSearchSnapshot)
        extracted = snapshot.extraction((0, 1, 2))
        permission = self.journal.binding.provider_permission
        binding = OfficialWebCollectionBinding.model_validate(
            {
                **self.journal.binding.model_dump(),
                "operation_id": UUID(int=9001),
                "request": extracted,
                "page_permissions": tuple(
                    WebPagePermission(
                        url=page.url,
                        permission=permission.model_copy(
                            update={"model_text": page.ordinal != 1}
                        ),
                    )
                    for page in extracted.pages
                ),
            }
        )
        self.advance(
            OfficialWebCollectionRecord(
                binding=binding,
                revision=1,
                state="reserved",
                updated_at=binding.created_at,
            ),
            "register",
        )
        self.advance(self.journal.dispatch(datetime.now(UTC)), "dispatch")
        # A long Chinese/emoji page proves character/UTF-8 hashing and truncation.
        body = encoded(
            dict(
                results=[
                    dict(
                        url=extracted.pages[0].url,
                        raw_content="實際取得的更新😀" * 6000,
                    ),
                    dict(
                        url=extracted.pages[1].url,
                        raw_content="Display-only page must not enter a model.",
                    ),
                ],
                failed_results=[
                    dict(url=extracted.pages[2].url, error="Synthetic page unavailable")
                ],
            )
        ).encode()
        self.observed(body)
        projection = project_web_extract(body, extracted, datetime.now(UTC))
        self.advance(self.journal.project(projection, datetime.now(UTC)), "project")


def install(proof: Proof) -> None:
    base_install(proof)
    bodies = ((values.TIME_SIGNATURE, values.TIME), (sql.SIGNATURE, sql.READ))
    proof.run(
        "install-private-read-only-web-event-reader",
        "".join(body for _, body in bodies)
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{name} FROM PUBLIC;"
            for name, _ in bodies
        )
        # Inherited75 plus bounded synthetic100+100. Production limits unchanged.
        + "UPDATE gmi.model_risk_control SET max_held_units=375;",
        role="postgres",
    )


def substitute(
    record: dict[str, Any], attempt: ProductAttempt, *, reseal: bool = True
) -> str:
    """Inject an inconsistent retained page with otherwise matching product seal."""
    raw = encoded(record).encode()
    operation = record["binding"]["operation_id"]
    journal = byte_sql(raw)
    current = attempt.model_dump(mode="json")
    receipt = next(
        c["receipt"]
        for c in current["source_charges"]
        if c["receipt"] and c["receipt"]["operation_id"] == operation
    )
    receipt["journal_sha256"] = fingerprint(record)
    command = (
        f"UPDATE gmi.official_web_collection_records SET content={journal},record=convert_from({journal},'UTF8')::jsonb WHERE operation_id='{operation}';"
        f"UPDATE gmi.daily_product_attempts SET revision=revision+1,state=convert_from({byte_sql(encoded(current).encode())},'UTF8')::jsonb WHERE attempt_id='{attempt.attempt_id}';"
    )
    if reseal:
        command += (
            f"UPDATE gmi.official_web_collection_events SET record_sha256='{fingerprint(record)}' "
            f"WHERE operation_id='{operation}' AND revision={record['revision']};"
        )
    return command


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    fixture = Fixture(proof, 1)
    baseline_empty = readback(proof, "empty-before")
    assert fixture.read("no-registered-pages-is-not-whole-C-absence") == dict(
        records=[], collection_sha256=[]
    )
    assert readback(proof, "empty-read-is-nonmutating") == baseline_empty
    fixture.collect()
    before_money = readback(proof, "before-known-extraction-money")
    proof.run(
        "unknown-money-blocks-model-evidence",
        fixture.query(),
        owner=1,
        error="Web event source accounting unavailable.",
    )
    assert readback(proof, "unknown-money-preserved") == before_money
    fixture.settle()
    fixture.records.append(fixture.journal)
    stable = readback(proof, "known-source-baseline")
    result = fixture.read("exact-permitted-excerpts-from-retained-pages")
    assert result == fixture.expected()
    assert len(result["records"]) == 1
    assert result["records"][0]["page"]["locally_truncated"] is True
    assert result["records"][0]["page"]["received_characters"] > 32768
    assert all(row.credits is None for row in fixture.records)
    assert fixture.read("repeat-read-is-not-collection-or-settlement") == result
    assert readback(proof, "reads-preserve-fees-day-journals") == stable
    proof.run(
        "cross-owner-refused",
        fixture.query(),
        owner=2,
        error="Web event owner unavailable.",
    )
    proof.run(
        "runtime-has-no-new-grant",
        fixture.query(),
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function",
    )
    original = fixture.journal.model_dump(mode="json")
    cases = {
        "changed-excerpt": (
            ("snapshot", "pages", 0, "excerpt"),
            "Invented replacement.",
        ),
        "changed-page-hash": (("snapshot", "pages", 0, "excerpt_sha256"), "a" * 64),
        "claimed-publication-date": (
            ("snapshot", "pages", 0, "published_at"),
            "2026-01-01T00:00:00Z",
        ),
        "claimed-verified-authorship": (
            ("snapshot", "pages", 0, "publisher_authorship"),
            "verified",
        ),
        "invented-failed-page": (
            ("snapshot", "pages", 2, "excerpt"),
            "Invented success",
        ),
        "changed-candidate": (
            ("snapshot", "pages", 0, "candidate", "url"),
            "https://other.example.test/",
        ),
        "missing-page": (("snapshot", "pages"), original["snapshot"]["pages"][:2]),
        "future-journal": (
            ("updated_at",),
            (datetime.now(UTC) + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        ),
        "bad-response-hash": (("snapshot", "response_sha256"), "not-a-hash"),
    }
    for name, (path, value) in cases.items():
        changed = deepcopy(original)
        parent: Any = changed
        for key in path[:-1]:
            parent = parent[key]
        assert parent[path[-1]] != value
        parent[path[-1]] = value
        proof.run(
            name,
            substitute(changed, fixture.attempt) + fixture.query(),
            owner=1,
            role="postgres",
            error="Web ",
        )
    proof.run(
        "latest-event-seal-differs",
        f"UPDATE gmi.official_web_collection_events SET record_sha256='{'a' * 64}' WHERE operation_id='{fixture.journal.binding.operation_id}' AND revision={fixture.journal.revision};"
        + fixture.query(),
        owner=1,
        role="postgres",
        error="Web event journal seal differs.",
    )
    proof.run(
        "initial-registration-seal-differs",
        f"UPDATE gmi.official_web_collection_events SET record_sha256='{'a' * 64}' WHERE operation_id='{fixture.journal.binding.operation_id}' AND revision=1;"
        f"UPDATE gmi.official_web_collection_events SET previous_sha256='{'a' * 64}' WHERE operation_id='{fixture.journal.binding.operation_id}' AND revision=2;"
        + fixture.query(),
        owner=1,
        role="postgres",
        error="Web event registered binding differs.",
    )
    assert readback(proof, "all-refusals-rolled-back-and-fees-unchanged") == stable

    failed = Fixture(proof, 2)
    failed.advance(failed.journal, "register")
    failed.advance(failed.journal.dispatch(datetime.now(UTC)), "dispatch")
    failed.advance(failed.journal.fail("web_timeout", datetime.now(UTC)), "fail")
    failed.settle()
    failed.records.append(failed.journal)
    assert (
        failed.read("ordinary-source-failure-retains-sealed-gap") == failed.expected()
    )
    released = Fixture(proof, 3)
    released.advance(released.journal, "register")
    released.advance(
        released.journal.release("source_wait_expired", datetime.now(UTC)), "release"
    )
    released.records.append(released.journal)
    assert (
        released.read("undispatched-release-is-not-zero-cost-success")
        == released.expected()
    )
    verify_retained_text(proof, fixture)
    final = readback(proof, "independent-final-readback")
    actual = proof.run(
        "exact-function-definition",
        f"SELECT prosrc FROM pg_proc WHERE oid='gmi.{sql.SIGNATURE}'::regprocedure",
        role="postgres",
    )
    assert actual.strip() == sql.READ.split("$web_event_input$")[1].strip()
    assert (
        proof.run(
            "private-invoker-ACL",
            f"SELECT NOT prosecdef AND NOT has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE') FROM pg_proc WHERE oid='gmi.{sql.SIGNATURE}'::regprocedure",
            role="postgres",
        )
        == "t"
    )
    return dict(
        status="passed",
        scope=__doc__,
        readback=final,
        calls=proof.calls,
        records=len(result["records"]),
        seals=len(result["collection_sha256"]),
    )


def verify_retained_text(proof: Proof, fixture: Fixture) -> None:
    """Repeatable read-only supplement over already committed synthetic records."""
    from hashlib import sha256

    stable = readback(proof, "text-supplement-before")
    assert fixture.read("text-supplement-valid") == fixture.expected()
    for name, excerpt in (
        ("ascii-blank", " \t\r\n"),
        ("unicode-blank", "\u00a0\u3000\u2028"),
        ("control-character", "invalid\u007ftext"),
    ):
        changed = deepcopy(fixture.journal.model_dump(mode="json"))
        page = changed["snapshot"]["pages"][0]
        digest = sha256(excerpt.encode()).hexdigest()
        page.update(
            excerpt=excerpt,
            excerpt_sha256=digest,
            received_characters=len(excerpt),
            received_content_sha256=digest,
            locally_truncated=False,
        )
        proof.run(
            name,
            substitute(changed, fixture.attempt) + fixture.query(),
            owner=1,
            role="postgres",
            error="Web event retained excerpt differs.",
        )
    proof.run(
        "broken-intermediate-event-chain",
        f"UPDATE gmi.official_web_collection_events SET previous_sha256='{'a' * 64}' WHERE operation_id='{fixture.journal.binding.operation_id}' AND revision=3;"
        + fixture.query(),
        owner=1,
        role="postgres",
        error="Web event journal seal differs.",
    )
    assert readback(proof, "text-supplement-preserves-custody-fees") == stable


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps({k: v for k, v in result.items() if k not in {"readback", "calls"}})
    )


if __name__ == "__main__":
    main()
