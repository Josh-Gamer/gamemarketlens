"""Check the four scoped operations on the isolated synthetic predecessor."""

from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.quality_pair import (
    valley_returned_manifest as study,
)
from game_market_intel.storage.postgresql.postreview_upgrade import CONTROL
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def verify(admin, owner, foreign, bind, control, managed, denied, *, traditional_only):
    suffix = (admin.url.database or "").removeprefix("gmi_g16w_")
    if (
        admin.url.host != "127.0.0.1"
        or admin.url.database != "gmi_g16w_" + suffix
        or admin.url.username != "gmi_g16w_admin_" + suffix
        or len(suffix) != 12
        or any(c not in "0123456789abcdef" for c in suffix)
    ):
        raise ValueError("A task-owned isolated database is required.")

    def digest(s):
        return sha256(s.encode()).hexdigest()

    read, start, stop = (
        "read_returned_quotes",
        "open_returned_quotes",
        "stop_returned_quotes",
    )
    previous = control("read_valley_quotes")
    preview = digest("fixture three returned translations")
    token = study.ROOT + ":" + preview
    denied(lambda: control(start, token))
    assert previous["lineage"] != study.CLOSED_LINEAGE
    with admin.begin() as conn:
        sql = conn.exec_driver_sql
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        definition = body(conn, CONTROL)
        assert definition.count(study.CLOSED_LINEAGE) == 1
        sql(
            definition.replace(study.CLOSED_LINEAGE, previous["lineage"]),
            execution_options={"no_parameters": True},
        )
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")

    denied(lambda: control(start, token, foreign))
    denied(lambda: control(start, digest("other manifest") + ":" + preview))
    opened = control(start, token)
    denied(lambda: control(start, study.ROOT + ":" + digest("other preview")))
    assert control(start, token)["cases"] == opened["cases"]
    assert [r["ordinal"] for r in opened["cases"]] == [106, 107, 108, 110]
    assert sum(r["reserve"] for r in opened["cases"]) == 969_616_000
    assert len({r["deadline"] for r in opened["cases"]}) == 1

    def claim(i, key, ticket=None, who=owner):
        with bind(who) as (s, ledger):
            n = nodes[i]
            history = ledger.history(n)
            value = ledger.reserve(n, key, history.lineage, ticket)
            s.commit()
            return value.state

    nodes = {n.ordinal: n for n in study.NODES}
    denied(lambda: claim(106, digest("wrong preview")))
    denied(lambda: claim(106, preview, who=foreign))
    denied(lambda: claim(107, digest("premature")))
    path = [106, 107, 110] if traditional_only else list(nodes)
    spent = 0
    for i, ordinal in enumerate(path):
        node = nodes[ordinal]
        key = preview if i == 0 else digest("fixture-" + str(ordinal))
        with bind(owner) as (_, ledger):
            assert [p.ordinal for p in ledger.history(node).parents] == path[:i]
        assert claim(ordinal, key) == claim(ordinal, key) == "reserved"
        held = control(read)
        day = next(r["account_day"] for r in held["cases"] if r["ordinal"] == ordinal)
        baseline_day = opened["days"].get(day, {})
        for book in ("account", "shared"):
            assert held[book][:2] == [
                opened[book][0] + node.reserve,
                opened[book][1] + spent,
            ]
        assert (
            held["days"][day]["held_units"]
            == baseline_day.get("held_units", 0) + node.reserve
        )
        ticket = UUID(
            next(r["confirmation"] for r in held["cases"] if r["ordinal"] == ordinal)
        )
        assert claim(ordinal, key, ticket) == "dispatch"
        assert claim(ordinal, key, ticket) == "already_invoked"
        assert claim(ordinal, key) == "unknown_dispatch"
        if ordinal < 110:
            denied(lambda: claim(110, digest("another while active")))
        obs = dict(
            operation=str(node.operation),
            request_sha256=key,
            model="gpt-6-luna",
            response_id="resp_fixture_returned_" + str(ordinal),
            response_sha256=digest(str(ordinal)),
            status="completed",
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
        denied(lambda: managed(node, obs, bill, "usable", 109))
        nxt = path[i + 1] if i + 1 < len(path) else None
        assert managed(node, obs, bill, "usable", nxt)
        assert not managed(node, obs, bill, "usable", nxt)
        spent += 32_000
        settled = control(read)
        for book in ("account", "shared"):
            assert settled[book] == [
                opened[book][0],
                opened[book][1] + spent,
                *opened[book][2:],
            ]
        for col in ("held_units", "successful_reports", "paid_attempts"):
            assert settled["days"][day][col] == baseline_day.get(col, 0)
        assert (
            settled["days"][day]["spent_units"]
            == baseline_day.get("spent_units", 0) + spent
        )
        if traditional_only and ordinal == 107:
            denied(lambda: claim(108, digest("unapproved English final")))

    closed = control(stop)
    denied(lambda: control(start, token))
    assert [r["ordinal"] for r in closed["cases"] if r["invoked_at"]] == path
    assert all(r["stopped_at"] for r in closed["cases"])
    assert control("read_valley_quotes")["cases"] == previous["cases"]
    return dict(path=path, total_nano_usd=spent, held_delta=0, synthetic=True)
