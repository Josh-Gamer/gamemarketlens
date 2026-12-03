"""Account for each language final against a closed synthetic cohort in isolation."""

from hashlib import sha256
from uuid import UUID

from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as study,
)
from game_market_intel.storage.postgresql.postreview_upgrade import CONTROL
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def verify(admin, owner, foreign, bind, control, managed, denied):
    suffix = (admin.url.database or "").removeprefix("gmi_g16w_")
    if (
        admin.url.host != "127.0.0.1"
        or admin.url.database != "gmi_g16w_" + suffix
        or admin.url.username != "gmi_g16w_admin_" + suffix
        or len(suffix) != 12
        or any(c not in "0123456789abcdef" for c in suffix)
    ):
        raise ValueError("Expected the isolated task database.")

    def digest(value):
        return sha256(value.encode()).hexdigest()

    read, start, stop = "read_scoped_finals", "open_scoped_finals", "stop_scoped_finals"
    roots = [digest(f"scoped-preview-{f.node.ordinal}") for f in study.FINALS]
    token = ":".join([study.ROOT, *roots])
    previous = control("read_cohort")
    denied(lambda: control(start, token))
    # Only substitute the synthetic predecessor receipts, after checking the real
    # pins refuse them. Exercise unchanged permission, reservation and receipt SQL.
    pins = []
    for f in study.FINALS:
        with bind(owner) as (_, ledger):
            old = ledger.history(f.sample.nodes[f.previous - f.sample.start])
        assert (
            old.owner == owner and old.stopped and old.response_bound and old.report_id
        )
        parent = old.settled_self
        assert parent and parent.ordinal == f.previous and parent.verdict == "usable"
        pins.extend(
            zip(
                (f.request, f.observation, f.parsed),
                (parent.request, parent.observation, parent.parsed),
                strict=True,
            )
        )
    with admin.begin() as c:
        sql = c.exec_driver_sql
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        sql("SET LOCAL ROLE gmi_auth_function_owner")
        definition = body(c, CONTROL)
        for actual, synthetic in pins:
            assert definition.count(actual) == 1 and actual != synthetic
            definition = definition.replace(actual, synthetic)
        sql(definition, execution_options={"no_parameters": True})
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")

    denied(lambda: control(start, token, foreign))
    denied(lambda: control(start, ":".join([study.ROOT, *([roots[1]] * 4)])))
    denied(lambda: control(start, study.ROOT + ":skip:skip:skip:skip"))
    initial = control(start, token)
    assert control(start, token)["cases"] == initial["cases"]
    denied(lambda: control(start, ":".join([study.ROOT, *roots[::-1]])))
    assert [r["ordinal"] for r in initial["cases"]] == [111, 112, 113, 114]
    assert [r["root"] for r in initial["cases"]] == roots
    assert sum(r["reserve"] for r in initial["cases"]) == study.MAXIMUM_NANO_USD

    def claim(node, key, ticket=None, who=owner):
        with bind(who) as (session, ledger):
            history = ledger.history(node)
            assert not history.parents and history.report_id
            value = ledger.reserve(node, key, history.lineage, ticket)
            session.commit()
            return value.state

    spent = 0
    for i, final in enumerate(study.FINALS):
        n, root = final.node, roots[i]
        denied(lambda: claim(n, root, who=foreign))
        denied(lambda: claim(n, roots[(i + 1) % 4]))
        assert claim(n, root) == claim(n, root) == "reserved"
        held = control(read)
        row = next(r for r in held["cases"] if r["ordinal"] == n.ordinal)
        day = row["account_day"]
        baseline = initial["days"].get(day, {})
        for book in ("shared", "account"):
            assert held[book][:2] == [
                initial[book][0] + n.reserve,
                initial[book][1] + spent,
            ]
        assert (
            held["days"][day]["held_units"] == baseline.get("held_units", 0) + n.reserve
        )
        if i + 1 < len(study.FINALS):
            denied(lambda: claim(study.FINALS[i + 1].node, roots[i + 1]))
        ticket = UUID(row["confirmation"])
        assert claim(n, root, ticket) == "dispatch"
        assert claim(n, root, ticket) == "already_invoked"
        assert claim(n, root) == "unknown_dispatch"
        obs = dict(
            operation=str(n.operation),
            request_sha256=root,
            model="gpt-6-luna",
            response_id=f"resp_fixture_scoped_{n.ordinal}",
            response_sha256=digest(str(n.ordinal)),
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
        assert managed(n, obs, None, None, None)
        assert not managed(n, obs, None, None, None)
        denied(lambda: managed(n, obs, bill, "usable", 114))
        verdict = "invalid" if i == 2 else "usable"
        assert managed(n, obs, bill, verdict, None)
        assert not managed(n, obs, bill, verdict, None)
        spent += 32_000
        settled = control(read)
        for book in ("shared", "account"):
            assert settled[book] == [
                initial[book][0],
                initial[book][1] + spent,
                *initial[book][2:],
            ]
        for key in ("held_units", "successful_reports", "paid_attempts"):
            assert settled["days"][day][key] == baseline.get(key, 0)
        assert (
            settled["days"][day]["spent_units"]
            == baseline.get("spent_units", 0) + spent
        )
    closed = control(stop)
    denied(lambda: control(start, token))
    assert all(r["stopped_at"] and r["actual_units"] == 32_000 for r in closed["cases"])
    assert control("read_cohort")["cases"] == previous["cases"]
    return dict(
        synthetic=True,
        settled=4,
        spent_nano_usd=spent,
        held_delta=0,
        repeated_settlements=0,
        repeated_dispatches=0,
        original_cases_unchanged=True,
    )
