"""Private synthetic records, independent seals, no database or providers."""

from __future__ import annotations

from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Kind,
    Ticket,
)
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_contacts,
    evaluation_journal,
)
from tools.verification.experiment_journal_audit import fixture
from tools.verification.experiment_journal_probe import probe

if TYPE_CHECKING:
    from test_experiment_accounting import NOW, ORDER, first
else:
    from tests.unit.test_experiment_accounting import NOW, ORDER, first


TICKET = Ticket(
    ticket=uuid4(),
    binding="a" * 64,
    lane=1,
    opens=NOW,
    deadline=NOW + timedelta(hours=1),
    stopped=None,
)


def inputs() -> tuple[tuple[Entry, ...], Record]:
    request, reply = fixture(1)
    body = request.model_dump_json().encode()
    output = reply.model_dump_json().encode()
    op = reply.remote.binding.operation_id
    row = first().model_copy(
        update={
            "operation": op,
            "request": sha256(body).hexdigest(),
            "response": sha256(reply.remote.response_id.encode()).hexdigest(),
            "evidence": sha256(output).hexdigest(),
        }
    )
    entries = []
    agent1, agent2 = uuid4(), uuid4()
    prior = TICKET.binding
    items: tuple[tuple[Kind, bytes], ...] = (
        ("collection", b"marker"),
        ("request", body),
        ("dispatch", op.bytes + sha256(body).digest()),
        ("response", output),
    )
    for seq, (kind, data) in enumerate(items, 1):
        check = sha256(data).hexdigest()
        pin = check if seq == 4 else row.pin
        worker = None if seq == 4 else agent2 if seq == 3 else agent1
        gen = None if seq == 4 else 2 if seq == 3 else 1
        pos = int(seq != 1)
        fields = [
            "paired-entry-v1",
            str(TICKET.ticket),
            str(seq),
            prior,
            kind,
            str(pos),
            pin,
            check,
            str(worker or "-"),
            str(gen or "-"),
        ]
        head = sha256("/".join(fields).encode()).hexdigest()
        entries.append(
            Entry(
                ticket=TICKET.ticket,
                seq=seq,
                kind=kind,
                position=pos,
                prior=prior,
                evidence=pin,
                checksum=check,
                head=head,
                recorded=NOW + timedelta(seconds=2 * int(seq >= 3)),
                worker=worker,
                generation=gen,
                content=data,
            )
        )
        prior = head
    return tuple(entries), row


def read(
    entries: tuple[Entry, ...],
    row: Record,
    *,
    ticket: Ticket = TICKET,
    head: str | None = None,
) -> Journal:
    return Journal.read(
        ORDER,
        ticket,
        entries,
        (row,),
        expected=ORDER.key,
        head=head or entries[-1].head,
        policy=calibrated_cost_policy(synthetic=True),
    )


def test_separate_reserve_unknown_bind_and_terminal() -> None:
    entries, row = inputs()
    partial = row.model_copy(
        update={
            "state": None,
            "postings": row.postings[:1],
            "consumed": None,
            "bill": None,
            "evidence": None,
        }
    )
    missing = partial.model_copy(update={"response": None})
    unissued = missing.model_copy(update={"dispatched": None})
    assert read(entries[:2], unissued).steps[0].state == "reserved"
    assert read(entries[:3], missing).steps[0].state == "unknown"
    assert read(entries[:3], partial).steps[0].state == "bound"
    complete = read(entries, row)
    assert complete.steps[0].state == "done"
    assert complete.steps[0].prepared.worker != entries[2].worker
    assert (
        read(entries, row.model_copy(update={"state": "invalid"})).steps[0].state
        == "failed"
    )
    with pytest.raises(ValueError):
        read(entries[:3], row)
    with pytest.raises(ValueError):
        read(entries, missing)
    with pytest.raises(ValueError):
        read(entries[:2], missing)
    with pytest.raises(ValueError):
        read(entries[:3], partial, head=complete.head)


def test_exact_chain_and_independent_statement() -> None:
    entries, row = inputs()
    for name, value in (
        ("worker", uuid4()),
        ("generation", 2),
        ("position", 9),
        ("prior", "f" * 64),
        ("ticket", uuid4()),
        ("seq", 4),
        ("content", b"other"),
        ("evidence", "e" * 64),
        ("recorded", TICKET.deadline),
        ("kind", "skip"),
    ):
        changed = entries[1].model_copy(update={name: value})
        with pytest.raises(ValueError):
            read((entries[0], changed, *entries[2:]), row)
    for field, alteration in (
        ("pin", "d" * 64),
        ("evidence", "b" * 64),
        ("operation", uuid4()),
        ("request", "c" * 64),
        ("response", "e" * 64),
        ("sample", ORDER.selections[1].sample),
        ("owner", uuid4()),
        ("slot", 2),
        ("consumed", 1),
        ("approval", "c" * 64),
        ("postings", row.postings[:1]),
    ):
        with pytest.raises(ValueError):
            read(entries, row.model_copy(update={field: alteration}))
    for change in ({"lane": 2}, {"lane": 0}, {"binding": "1" * 64}, {"stopped": NOW}):
        with pytest.raises(ValueError):
            read(entries, row, ticket=TICKET.model_copy(update=change))
    assert "resp_fixture" not in repr(read(entries, row).steps)
    assert "Isolated probe" not in repr(entries)


def test_disconnected_generation_only() -> None:
    script = probe().decode("ascii")
    assert script.startswith("set -eu") and script.endswith("READBACK\n")
    assert "##" not in script
    for source in (evaluation_journal, evaluation_actions):
        ddl = source.definitions()
        assert script.count(ddl) == 1
        assert ddl.count("REVOKE ALL ON FUNCTION") == 4
        assert "SECURITY DEFINER" not in ddl
        assert "gmi_authenticated_runtime" not in ddl
        assert "gmi_operator_runtime" not in ddl
        assert "GRANT EXECUTE" in ddl and "TO PUBLIC" not in ddl


def test_scoped_contacts_have_no_direct_public_or_runtime_grant() -> None:
    script = probe(contacts=True).decode("ascii")
    ddl = evaluation_contacts.definitions()
    assert script.count(ddl) == 1 and "##" not in script
    assert script.startswith("set -eu") and script.endswith("READBACK\n")
    assert ddl.count("CREATE FUNCTION gmi.evaluation_") == 4
    assert ddl.count("REVOKE ALL ON FUNCTION") == 4
    assert ddl.count("GRANT EXECUTE ON FUNCTION") == 4
    assert ddl.count("TO gmi_auth_function_owner;") == 5
    assert "ALTER TABLE gmi.evaluation_contacts FORCE ROW LEVEL SECURITY;" in ddl
    assert "SECURITY DEFINER" not in ddl and "TO PUBLIC" not in ddl
    assert "gmi_authenticated_runtime" not in ddl and "gmi_operator_runtime" not in ddl
    assert "ordinal BETWEEN 0 AND 30" in ddl
    assert "prior.received+interval '2 seconds'>stamp" in ddl
    assert "v.slot>23" in ddl
    assert "gmi.evaluation_risk(who,task,op,'confirm',amount)" in ddl
