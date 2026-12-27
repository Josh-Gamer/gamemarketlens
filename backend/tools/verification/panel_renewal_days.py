"""Build a second, independent two-day history in the SC166 PG18 mirror.

Create closed synthetic records from the outset on yesterday's UTC book.
Neither expired preview is usable. SC168 onwards exercises the normal live
role path with the original session and actual PostgreSQL clock.
"""

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from functools import partial

from sqlalchemy import text

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    ORDERED_FEES,
    OrderedHistory,
)
from game_market_intel.storage.postgresql import (
    evaluation_panel_choice,
    evaluation_panel_replacement,
)
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.verification import choice_panel_probe as choice
from tools.verification import citation_panel_probe as cell
from tools.verification import independent_panel_role_probe as roles
from tools.verification import panel_execution_probe as execution
from tools.verification import panel_renewal_mirror as renewal
from tools.verification import replacement_panel_probe as retired
from tools.verification.independent_panel_probe import _local
from tools.verification.offline_isolation import attest_offline_cli_guards


def _frames(c, owner, ordered):
    """Project only the three synthetic R4 cell records for verify_cell."""
    sql = c.exec_driver_sql
    approval = sql(
        "SELECT approval FROM panel_fixture.evaluation_rosters "
        "WHERE study=%s AND owner_id=%s",
        (ordered.study, owner),
    ).scalar_one()
    records = c.execute(
        text(_local(PROJECTION)),
        dict(study=ordered.study, owner=owner, approval=approval),
    ).scalars()
    index = {r["operation"]: r for r in records}
    assert len(index) == len(ordered.entries) == len(ORDERED_FEES)
    entries = sql(
        "SELECT kind,position,content FROM panel_fixture.evaluation_entries "
        "WHERE ticket=%s AND kind IN ('request','response') "
        "AND position BETWEEN 1 AND 3 ORDER BY seq",
        (ordered.ticket,),
    ).all()
    assert len(entries) == 6
    return tuple(
        (
            "cell_" + kind,
            0,
            pos,
            index[str(ordered.entries[pos - 1].operation)],
            bytes(content),
        )
        for kind, pos, content in entries
    )


def _archive(c, old, grant, born, slot, decision):
    """Seed a non-executable predecessor row, never ask for retrospective admission."""
    sql = c.exec_driver_sql
    assert slot in (1, 2) and grant.owner == old.owner
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SET LOCAL timezone='UTC'; SET LOCAL datestyle='ISO, MDY'; SET LOCAL jit=off")
    sql("SET LOCAL join_collapse_limit=4; SET LOCAL from_collapse_limit=4")
    closed = (
        evaluation_panel_replacement.CLOSED
        if slot == 1
        else evaluation_panel_choice.CLOSED
    )
    pins = dict(seal=old.seal, decision=decision)
    assert c.execute(text("SELECT " + _local(closed)), pins).scalar_one() is True
    ended, now = sql(
        "SELECT withdrawn,clock_timestamp() FROM panel_fixture.evaluation_plans "
        "WHERE study=%s AND owner_id=%s AND seal=%s",
        (old.study, old.owner, old.seal),
    ).one()
    opened = born + timedelta(minutes=1)
    assert ended < born < opened < grant.cutoff < now
    assert born.date() == ended.date() == grant.cutoff.date()
    sql("RESET ROLE")
    result = c.execute(
        text(
            "INSERT INTO panel_fixture.evaluation_panel_preview("
            "singleton,owner_id,study,seal,release,ticket,history_pin,"
            "projection_pin,ledger_pin,cutoff,old_seal,decision,born) "
            "VALUES (:slot,:owner,:study,:seal,:release,:task,:history,"
            ":projection,:ledger,:cutoff,:old_seal,:decision,:born)"
        ),
        dict(
            **asdict(grant), slot=slot, old_seal=old.seal, decision=decision, born=born
        ),
    )
    assert result.rowcount == 1
    return opened


def _closed(resources, task, proof, gateway, old, key, details, *, epoch, follow):
    admin, runtime = resources[:2]
    ledger, original = details
    assert __debug__ and original.synthetic and admin.url.host == "127.0.0.1"
    assert old.owner == proof.owner
    with admin.begin() as c:
        sql = c.exec_driver_sql
        today = sql("SELECT (clock_timestamp() AT TIME ZONE 'UTC')::date").scalar_one()
        assert epoch.date() + timedelta(days=1) == today
        retired._balances(c, same_day=True)
        info, history, pointers = cell._facts(c, old)
        assert history is False and pointers is True
        ordered = OrderedHistory.model_validate_json(json.dumps(info))
        assert tuple(r.paid for r in ordered.entries) == ORDERED_FEES
        frames = _frames(c, old.owner, ordered)
        born = epoch + timedelta(hours=10)
        first = execution._grant(task, old.owner, ledger, born, "preview", old.release)
        assert first.task != key
        opened = _archive(c, old, first, born, 1, ordered.decision)
    with admin.begin() as c:
        fifth, ticket = retired._enroll(c, first, original, archived=opened)
    ordered, excluded = retired._settle(
        admin, fifth, ticket, original, ordered, frames, same_day=True
    )
    with admin.begin() as c:
        choice._books(c, excluded, same_day=True)
        choice._install(c, runtime.authenticated_engine.url.username)
        born = epoch + timedelta(hours=11)
        second = execution._grant(task, old.owner, ledger, born, "r6-preview", "e" * 40)
        opened = _archive(c, fifth, second, born, 2, excluded.decision)
    with admin.begin() as c:
        sixth, ticket, pin, plan = choice._enroll(
            c, original, second, first, archived=opened
        )
    unknown = execution._close(
        admin, sixth, ticket, pin, original, ordered, frames, plan, same_day=True
    )
    assert unknown.checked.date() == epoch.date()
    assert renewal._authorized(admin, proof).date() == today
    return execution._resume(
        resources,
        task,
        proof,
        gateway,
        sixth,
        ticket,
        (ledger, original, ordered, excluded),
        unknown,
        follow,
        same_day=True,
    )


def _run(resources, task, proof, gateway, *, follow):
    yesterday = datetime.now(UTC) - timedelta(days=1)
    epoch = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
    return roles._run(
        resources,
        task,
        proof,
        gateway,
        contract=retired.CONTRACT,
        install=partial(retired._install, epoch=epoch),
        exercise=partial(_closed, epoch=epoch, follow=follow),
        seed_opened=epoch + timedelta(hours=7),
        epoch=epoch,
    )


def probe(resources, task, proof, gateway, *, checkpoint=False, exercise=None):
    """Use a fresh task and its own session, separate from the 1+4 exercise."""
    attest_offline_cli_guards()
    follow = partial(
        renewal.follow, checkpoint=checkpoint, exercise=exercise, production_days=True
    )
    return choice.probe(
        resources, task, proof, gateway, static_history=partial(_run, follow=follow)
    )
