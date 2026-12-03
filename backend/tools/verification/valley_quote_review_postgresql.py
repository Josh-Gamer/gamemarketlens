"""Verify SC101 on a task-owned isolated database using synthetic receipts."""

from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.quality_pair import (
    valley_quote_review_manifest as trial,
)
from game_market_intel.storage.postgresql import valley_quote_review_upgrade as schema
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def verify(
    admin,
    owner,
    foreign,
    bind,
    control,
    managed,
    denied,
    *,
    early_stop,
    only_traditional=False,
):
    """Exercise new accounting after the separately verified predecessor fixture."""
    suffix = (admin.url.database or "").removeprefix("gmi_g16w_")
    if (
        admin.url.host != "127.0.0.1"
        or admin.url.database != "gmi_g16w_" + suffix
        or admin.url.username != "gmi_g16w_admin_" + suffix
        or len(suffix) != 12
        or any(char not in "0123456789abcdef" for char in suffix)
    ):
        raise ValueError("Only a task-owned PostgreSQL fixture may run this test.")

    def digest(value):
        return sha256(value.encode()).hexdigest()

    start, read, stop = "open_valley_quotes", "read_valley_quotes", "stop_valley_quotes"
    preview = digest("synthetic three-comment preview")
    token = trial.ROOT + ":" + preview
    legacy = control("read_valley_review")
    # The exact production receipt ancestry must reject the synthetic predecessor
    # before substituting just its lineage inside the new opening predicate.
    denied(lambda: control(start, token))
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        definition = body(c, schema.CONTROL)
        prefix, branch = definition.split("IF quotes THEN\n            SELECT *", 1)
        assert branch.count(schema.history.CLOSED_LINEAGE) == 1
        assert legacy["lineage"] != schema.history.CLOSED_LINEAGE
        sql(
            prefix
            + "IF quotes THEN\n            SELECT *"
            + branch.replace(schema.history.CLOSED_LINEAGE, legacy["lineage"]),
            execution_options={"no_parameters": True},
        )
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")

    def reserve(node, key, ticket=None, *, who=owner):
        with bind(who) as (session, ledger):
            parents = ledger.history(node)
            result = ledger.reserve(node, key, parents.lineage, ticket)
            session.commit()
            return result.state

    denied(lambda: control(start, token, foreign))
    denied(lambda: control(start, digest("another manifest") + ":" + preview))
    initial = control(start, token)
    assert control(start, token)["cases"] == initial["cases"]
    denied(lambda: control(start, trial.ROOT + ":" + digest("different preview")))
    cases = initial["cases"]
    assert [r["ordinal"] for r in cases] == list(range(100, 106))
    assert {row["root"] for row in cases} == {preview}
    assert sum(row["reserve"] for row in cases) == trial.MAXIMUM_NANO_USD
    assert len({row["deadline"] for row in cases}) == 1
    denied(lambda: reserve(trial.NODES[0], digest("other first request")))
    denied(lambda: reserve(trial.NODES[0], preview, who=foreign))
    denied(lambda: reserve(trial.NODES[1], digest("earlier than the review")))
    seq = list(range(100, 106))
    if early_stop:
        seq = [100]
    elif only_traditional:
        seq = [100, 101, 102, 105]
    spent = 0
    for index, ordinal in enumerate(seq):
        node = trial.NODES[ordinal - 100]
        key = preview if ordinal == 100 else digest("fixture-prompt-" + str(ordinal))
        with bind(owner) as (_, ledger):
            assert [p.ordinal for p in ledger.history(node).parents] == seq[:index]
        assert reserve(node, key) == reserve(node, key) == "reserved"
        held = control(read)
        row = next(row for row in held["cases"] if row["ordinal"] == ordinal)
        for book in ("account", "shared"):
            assert held[book][:2] == [
                initial[book][0] + node.reserve,
                initial[book][1] + spent,
            ]
        day = row["account_day"]
        baseline = initial["days"].get(day, {})
        assert (
            held["days"][day]["held_units"]
            == baseline.get("held_units", 0) + node.reserve
        )
        ticket = UUID(row["confirmation"])
        assert reserve(node, key, ticket) == "dispatch"
        assert reserve(node, key, ticket) == "already_invoked"
        assert reserve(node, key) == "unknown_dispatch"
        if ordinal != 105:
            denied(lambda: reserve(trial.NODES[-1], digest("early while held")))

        obs = dict(
            operation=str(node.operation),
            request_sha256=key,
            response_id="resp_fixture_three_quotes_" + str(ordinal),
            response_sha256=digest("fixture-result-" + str(ordinal)),
            status="completed",
            model="gpt-6-luna",
        )
        bill = dict(
            model="gpt-6-luna",
            service_tier="default",
            usage=dict(
                input_tokens=120,
                output_tokens=40,
                total_tokens=160,
                input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                output_tokens_details=dict(reasoning_tokens=4),
            ),
        )
        assert managed(node, obs, None, None, None)
        assert not managed(node, obs, None, None, None)
        denied(lambda: managed(node, obs, bill, "usable", 99))
        if ordinal < 102:
            denied(lambda: managed(node, obs, bill, "usable", 104))
        allowed_next = seq[index + 1] if index + 1 < len(seq) else None
        assert managed(node, obs, bill, "usable", allowed_next)
        assert not managed(node, obs, bill, "usable", allowed_next)
        spent += 32_000
        settled = control(read)
        for book in ("account", "shared"):
            assert settled[book] == [
                initial[book][0],
                initial[book][1] + spent,
                *initial[book][2:],
            ]
        settled_row = next(r for r in settled["cases"] if r["ordinal"] == ordinal)
        assert settled_row["actual_units"] == 32_000
        for column in ("held_units", "paid_attempts", "successful_reports"):
            assert settled["days"][day][column] == baseline.get(column, 0)
        assert (
            settled["days"][day]["spent_units"]
            == baseline.get("spent_units", 0) + spent
        )
        if only_traditional and ordinal == 102:
            denied(lambda: reserve(trial.NODES[3], digest("English wording unchanged")))
            denied(
                lambda: reserve(trial.NODES[4], digest("Simplified wording unchanged"))
            )
    if early_stop:
        denied(
            lambda: reserve(trial.NODES[1], digest("unexpected revision after close"))
        )
    closed = control(stop)
    denied(lambda: control(start, token))
    assert sum(r["actual_units"] or 0 for r in closed["cases"]) == spent
    assert all(r["stopped_at"] for r in closed["cases"])
    assert [r["ordinal"] for r in closed["cases"] if r["invoked_at"]] == seq
    assert control("read_valley_review")["cases"] == legacy["cases"]
    return {
        "settled_ordinals": seq,
        "actual_nano_usd": spent,
        "remaining_active_risk_change": 0,
        "legacy_receipts_unchanged": True,
        "each_account_shared_day_charge_once": True,
        "registered": len(cases),
        "synthetic": True,
    }
