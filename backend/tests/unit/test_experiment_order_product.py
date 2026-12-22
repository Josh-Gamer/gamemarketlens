"""Synthetic order product only. No service, database, payment or real inputs."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import uuid4

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from test_experiment_review_books import recovered_case

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_review import (
    Decision,
    FieldCheck,
    Review,
    SourceCheck,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.services.experiment_key_order_recovery import CheckedProduct
from tools.experiment_order_evidence import ExpectedOrder
from tools.experiment_order_product import Command, prepare, readback
from tools.experiment_reference_claim import Unconfirmed

_ACTOR = digest("writer")
_PRIVATE = "synthetic private decision"


def _case() -> tuple[Registration, CheckedProduct, datetime]:
    _, view, _, suffix = recovered_case()
    paid = view.recovery_books
    assert paid

    def field(name: str) -> FieldCheck:
        return FieldCheck(
            field=name,
            source_sha256=digest(["source", name]),
            reading_sha256=digest(["reading", name]),
            meaning="kept",
            attribution="accurate",
            limits="intact",
            figures="exact",
        )

    source = SourceCheck(
        evidence="evidence",
        role="support",
        start=0,
        end=3,
        span_sha256=digest("abc"),
    )
    item = Decision(
        unit_id="unit",
        version=digest("claim"),
        action="accept",
        relation="observation",
        explanation=_PRIVATE,
        checked=(source,),
        fields=(field("text"), field("title")),
        counterevidence="none",
        shared_objection=False,
    )
    review = Review(
        graph_sha256=digest("graph"),
        language="en",
        material_sha256=digest("inputs"),
        decisions=(item,),
    )
    data = review.model_dump_json().encode()
    proof = paid.recovery.model_copy(
        update=dict(
            output=digest(review.model_dump(mode="json")),
            product=sha256(data).hexdigest(),
        )
    )
    when = suffix.target.order.opens.replace(microsecond=7059)
    return paid.registration, CheckedProduct(proof, data, 1), when


def _session(at: datetime, *, reader: bool = False) -> Mock:
    c = Mock(spec=Connection)
    c.engine = Mock(hide_parameters=True, echo=False)
    c._echo = False
    c.in_transaction.return_value = True
    c.in_nested_transaction.return_value = False
    raw = c.connection.driver_connection
    raw.autocommit = False
    raw.info.transaction_status = TransactionStatus.INTRANS
    row = c.exec_driver_sql.return_value
    row.one.return_value = (
        3 if reader else 2,
        at,
        True,
        digest("reader") if reader else _ACTOR,
        "on" if reader else "off",
        "repeatable read" if reader else "read committed",
        True,
        True,
    )
    row.scalar_one.return_value = at
    c.execute.return_value.scalar_one_or_none.return_value = True
    return c


def _prepare(packet: Registration, product: CheckedProduct, at: datetime) -> Command:
    return prepare(
        packet,
        product,
        request_id=uuid4(),
        actor=_ACTOR,
        operation=product.proof.operation,
        expires=at + timedelta(hours=9),
    )


def test_paid_product_authority_and_independent_order_readback() -> None:
    packet, product, at = _case()
    command = _prepare(packet, product, at)
    proof, pin = command.proof, command.expected
    expiry = at + timedelta(hours=9)
    stamp = expiry.strftime("%Y%m%d%H%M%S") + "007059"
    wire = (
        f"paid-language-recovery-v1/{pin.request_id}/{packet.order.owner}/"
        f"{proof.ticket}/{packet.seal}/{packet.deployment}/{proof.operation}/"
        f"{proof.request}/{proof.observation}/{proof.product}/"
        f"{proof.decision}/{proof.output}/{stamp}/{_ACTOR}"
    )
    sealed = ExpectedOrder(
        pin.request_id, sha256(wire.encode()).hexdigest(), _ACTOR, expiry
    )
    assert sealed == pin and proof == product.proof
    assert _PRIVATE not in repr(command)
    operator = _session(at)
    current = Mock()
    command.send(
        operator,
        sealed=sealed,
        observed=at,
        until=at + timedelta(seconds=12),
        current=current,
    )
    assert current.call_count == 2
    operator.execute.assert_called_once()
    operator.commit.assert_not_called()
    sql, params = operator.execute.call_args.args
    assert "gmi.study_restore_order(" in str(sql)
    assert "clock_timestamp()<:until" in str(sql)
    assert _PRIVATE not in str(sql)
    assert set(sql.compile().params) == params.keys()
    assert params["authority"] == sealed.authority
    assert params["expires"] == expiry
    assert params["proof"] == proof.model_dump_json()
    assert params["document"] == product.document

    # This proves a historical commit only. The separate permission check
    # rejects expiry before any active reference to the stored product.
    reader = _session(expiry + timedelta(seconds=1), reader=True)
    result = reader.execute.return_value.one
    result.return_value = (1, True)
    assert readback(reader, packet, proof, sealed)
    query, args = reader.execute.call_args.args
    assert "o.approved_tx IS DISTINCT FROM" in str(query)
    assert "o.reviewed_at<o.expires" in str(query)
    assert "document" not in args and _PRIVATE not in repr(args)
    assert set(query.compile().params) == args.keys()
    result.return_value = (0, None)
    assert not readback(reader, packet, proof, sealed)
    for conflict in ((2, True), (1, False), (1, None)):
        result.return_value = conflict
        with pytest.raises(Unconfirmed):
            readback(reader, packet, proof, sealed)
    with pytest.raises(Unconfirmed):
        readback(operator, packet, proof, sealed)
    with pytest.raises(Unconfirmed):
        readback(reader, packet, proof, replace(sealed, actor=digest("other")))
    operator.execute.assert_called_once()


def test_noncanonical_or_misbound_product_never_armed() -> None:
    packet, product, at = _case()
    proof = product.proof
    assert packet.continuation and packet.continuation.review
    for wrong in (
        {"operation": packet.continuation.review.failed},
        {"ticket": uuid4()},
        {"seal": digest("different registration")},
        {"product": digest("wrong product")},
        {"output": digest("wrong output")},
        {"protocol": digest("wrong version")},
        {"consumed": packet.budget.items[11] + 1},
    ):
        with pytest.raises(PermissionError):
            _prepare(packet, replace(product, proof=proof.model_copy(update=wrong)), at)
    for changes in (0, 2, True):
        with pytest.raises(PermissionError):
            _prepare(packet, replace(product, changes=changes), at)
    review = Review.model_validate_json(product.document)
    item = review.decisions[0]
    duplicate = item.model_copy(update={"fields": (item.fields[0], item.fields[0])})
    for body in (
        review.model_copy(update={"language": "zh-CN"}),
        review.model_copy(update={"decisions": (item, item)}),
        review.model_copy(update={"decisions": (duplicate,)}),
    ):
        data = body.model_dump_json().encode()
        altered = proof.model_copy(
            update=dict(
                product=sha256(data).hexdigest(),
                output=digest(body.model_dump(mode="json")),
            )
        )
        with pytest.raises(PermissionError):
            _prepare(packet, CheckedProduct(altered, data, 1), at)
    for data in (product.document + b" ", _PRIVATE.encode(), b"x" * 1048577):
        altered = proof.model_copy(update={"product": sha256(data).hexdigest()})
        with pytest.raises(PermissionError) as error:
            _prepare(packet, CheckedProduct(altered, data, 1), at)
        assert _PRIVATE not in str(error.value)
        assert error.value.__context__ is None
    for op, expires in (
        (uuid4(), at),
        (proof.operation, at.replace(tzinfo=None)),
        (proof.operation, packet.order.opens),
    ):
        with pytest.raises(PermissionError):
            prepare(
                packet,
                product,
                request_id=uuid4(),
                actor=_ACTOR,
                expires=expires,
                operation=op,
            )


def test_attempts_are_consumed_even_on_loss_or_revocation() -> None:
    packet, product, at = _case()
    for mode in (
        "unsealed",
        "revoked",
        "expired",
        "reader",
        "visible",
        "echo",
        "missing_echo",
        "loss",
        "late",
        "denied",
        "revoked_after",
    ):
        command = _prepare(packet, product, at)
        confirmed = command.expected
        sealed = (
            replace(confirmed, request_id=uuid4()) if mode == "unsealed" else confirmed
        )
        c = _session(at, reader=mode == "reader")
        until = at if mode == "expired" else at + timedelta(seconds=12)
        current = Mock()
        if mode == "visible":
            c.engine.hide_parameters = False
        if mode == "echo":
            c._echo = True
        if mode == "missing_echo":
            del c._echo
        if mode == "revoked":
            current.side_effect = PermissionError(_PRIVATE)
        if mode == "revoked_after":
            current.side_effect = [None, PermissionError(_PRIVATE)]
        if mode == "loss":
            c.execute.side_effect = ConnectionError(_PRIVATE)
        if mode == "late":
            c.exec_driver_sql.return_value.scalar_one.return_value = until
        if mode == "denied":
            c.execute.return_value.scalar_one_or_none.return_value = False
        attempted = mode in ("loss", "late", "denied", "revoked_after")
        with pytest.raises(Unconfirmed if attempted else PermissionError) as caught:
            command.send(c, sealed=sealed, observed=at, until=until, current=current)
        assert _PRIVATE not in str(caught.value)
        assert caught.value.__context__ is None
        with pytest.raises(Unconfirmed):
            command.send(c, sealed=confirmed, observed=at, until=until, current=Mock())
        assert c.execute.call_count == int(attempted)
        c.commit.assert_not_called()


def test_only_one_concurrent_submission() -> None:
    packet, product, at = _case()
    command = _prepare(packet, product, at)
    writer = _session(at)

    def attempt() -> bool:
        try:
            command.send(
                writer,
                sealed=command.expected,
                observed=at,
                until=at + timedelta(seconds=12),
                current=Mock(),
            )
        except Unconfirmed:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        submitted = (pool.submit(attempt), pool.submit(attempt))
        assert sum(f.result() for f in submitted) == 1
    writer.execute.assert_called_once()
