"""One checked SC145 product, one attempted append, no model operation.

The host owns role-specific transactions, independent approval, revocation,
the durable attempt marker before send, commit or rollback, and reconciliation.
Never infer authority to retry from a missing receipt. No SQL arguments or
review text are returned. The decision on the evidence graph belongs to the
independent PaidReview verifier, not to this transport.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from threading import Lock
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_review import Review
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_key_order import (
    Recovery,
)
from game_market_intel.services.experiment_key_order_recovery import CheckedProduct
from tools.experiment_order_evidence import ExpectedOrder
from tools.experiment_reference_claim import Unconfirmed, _identity

_STORE = text("""
SELECT gmi.study_restore_order(
    :request_id,:owner,:task,:seal,:release,:authority,:expires,
    CAST(:proof AS jsonb),:document)
WHERE clock_timestamp()>=:observed AND clock_timestamp()<:until
""")

_READ = text("""
SELECT count(*),bool_and((
    o.request_id=:request_id AND o.ticket=:task AND o.operation=:operation
    AND o.authority=:authority AND o.actor=:actor AND o.expires=:expires
    AND o.proof=CAST(:proof AS jsonb)
    AND encode(sha256(o.document),'hex')=:product
    AND o.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
    AND o.reviewed_at BETWEEN p.withdrawn AND clock_timestamp()
    AND o.reviewed_at<o.expires AND t.stopped=p.withdrawn AND t.lane=1
    AND t.study=:study AND p.owner_id=:owner AND p.trial_id=:trial AND p.seal=:seal
    AND d.reviewed AND NOT d.verified12
    AND v.ticket=o.ticket AND v.slot=12 AND v.position=12
) IS TRUE)
FROM gmi.evaluation_key_orders o
LEFT JOIN gmi.evaluation_tickets t ON t.ticket=o.ticket
LEFT JOIN gmi.evaluation_plans p ON p.study=t.study
LEFT JOIN gmi.evaluation_drafts d ON d.ticket=o.ticket
LEFT JOIN gmi.evaluation_positions v ON v.operation=o.operation
WHERE o.request_id=:request_id OR o.authority=:authority
    OR o.ticket=:task OR o.operation=:operation
""")


def _expected(
    packet: Registration,
    proof: Recovery,
    request_id: UUID,
    actor: str,
    expires: datetime,
) -> ExpectedOrder:
    """Match the SC146 SQL authority preimage, including six UTC subsecond digits."""
    packet.pack()
    require_utc(expires)
    link = packet.continuation
    owner = packet.order.owner
    if (
        type(proof) is not Recovery
        or Recovery.model_validate_json(proof.model_dump_json()) != proof
        or not link
        or not link.review
        or not link.draft
        or link.recovery is not None
        or (proof.seal, proof.ticket) != (packet.seal, link.ticket)
        or proof.operation in (*link.execution_positions, link.review.failed, owner)
        or proof.consumed > packet.budget.items[11]
        or proof.response == link.draft.response_hash
        or expires <= packet.order.opens
        or request_id in (owner, proof.ticket, proof.operation)
    ):
        raise PermissionError("Different paid review.")
    fields = (
        "paid-language-recovery-v1",
        str(request_id),
        str(owner),
        str(proof.ticket),
        proof.seal,
        packet.deployment,
        str(proof.operation),
        proof.request,
        proof.observation,
        proof.product,
        proof.decision,
        proof.output,
        expires.strftime("%Y%m%d%H%M%S%f"),
        actor,
    )
    authority = sha256("/".join(fields).encode("utf-8")).hexdigest()
    expected = ExpectedOrder(request_id, authority, actor, expires)
    expected.check()
    return expected


def _validated(product: CheckedProduct, operation: UUID) -> Recovery:
    proof, document = product.proof, product.document
    if (
        type(product) is not CheckedProduct
        or type(document) is not bytes
        or not 0 < len(document) <= 1048576
        or proof.product != sha256(document).hexdigest()
        or proof.operation != operation
    ):
        raise ValueError("Unbound order product.")
    review = Review.model_validate_json(document)
    items = review.decisions
    if (
        review.language != "en"
        or review.model_dump_json().encode("utf-8") != document
        or digest(review.model_dump(mode="json")) != proof.output
        or len({d.unit_id for d in items}) != len(items)
        or any(len({f.field for f in d.fields}) != len(d.fields) for d in items)
        or type(product.changes) is not int
        or not 1 <= product.changes <= sum(len(d.fields) > 1 for d in items)
    ):
        raise ValueError("Inconsistent order product.")
    return proof


@dataclass(frozen=True, repr=False, slots=True)
class Command:
    proof: Recovery
    expected: ExpectedOrder
    __submit: Callable[
        [Connection, ExpectedOrder, datetime, datetime, Callable[[], None]], None
    ]

    def send(
        self,
        operator: Connection,
        *,
        sealed: ExpectedOrder,
        observed: datetime,
        until: datetime,
        current: Callable[[], None],
    ) -> None:
        """Only after a durable claim. Caller must roll back on any exception."""
        self.__submit(operator, sealed, observed, until, current)


def prepare(
    packet: Registration,
    product: CheckedProduct,
    *,
    request_id: UUID,
    actor: str,
    expires: datetime,
    operation: UUID,
) -> Command:
    """Seal verified bytes in memory. All public results are metadata only."""
    try:
        proof = _validated(product, operation)
        expected = _expected(packet, proof, request_id, actor, expires)
        wire = proof.model_dump_json()
        payload = product.document
        owner, release = packet.order.owner, packet.deployment
    except Exception:
        pass
    else:
        return _command(owner, release, wire, expected, payload)
    raise PermissionError("Invalid operator review product.")


def _command(
    owner: UUID, release: str, wire: str, pin: ExpectedOrder, payload: bytes | None
) -> Command:
    lock = Lock()

    def submit(
        operator: Connection,
        sealed: ExpectedOrder,
        observed: datetime,
        until: datetime,
        current: Callable[[], None],
    ) -> None:
        nonlocal payload
        with lock:
            data, payload = payload, None
        if data is None:
            raise Unconfirmed("Review slot consumed. Reconcile independently.")
        attempted = False
        try:
            require_utc(observed)
            require_utc(until)
            if (
                type(sealed) is not ExpectedOrder
                or sealed != pin
                or not observed < until <= pin.expires
                or operator.engine.hide_parameters is not True
                or operator.engine.echo
                or getattr(operator, "_echo", None) is not False
            ):
                raise PermissionError
            sealed.check()
            proof = Recovery.model_validate_json(wire)
            _, at = _identity(operator, reader=False, actor=pin.actor)
            if not observed <= at < until:
                raise PermissionError
            current()
            attempted = True
            accepted = operator.execute(
                _STORE,
                dict(
                    request_id=pin.request_id,
                    owner=owner,
                    task=proof.ticket,
                    seal=proof.seal,
                    release=release,
                    authority=pin.authority,
                    expires=pin.expires,
                    proof=wire,
                    document=data,
                    observed=observed,
                    until=until,
                ),
            ).scalar_one_or_none()
            if accepted is True:
                end = operator.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
                require_utc(end)
                if at <= end < until:
                    current()
                    return
        except Exception:
            pass
        finally:
            del data
        if attempted:
            raise Unconfirmed("Operator result unresolved. Roll back and reconcile.")
        raise PermissionError("Inactive or unverified operator approval.")

    return Command(Recovery.model_validate_json(wire), pin, submit)


def readback(
    reader: Connection,
    packet: Registration,
    proof: Recovery,
    expected_order: ExpectedOrder,
) -> bool:
    """Read a committed fact, even after expiry. Neither outcome permits a write."""
    try:
        expected = _expected(
            packet,
            proof,
            expected_order.request_id,
            expected_order.actor,
            expected_order.expires,
        )
        if type(expected_order) is not ExpectedOrder or expected != expected_order:
            raise PermissionError
        _identity(reader, reader=True, actor=expected.actor)
        count, exact = reader.execute(
            _READ,
            dict(
                request_id=expected.request_id,
                authority=expected.authority,
                actor=expected.actor,
                expires=expected.expires,
                task=proof.ticket,
                seal=proof.seal,
                operation=proof.operation,
                proof=proof.model_dump_json(),
                product=proof.product,
                study=packet.order.rules.study,
                owner=packet.order.owner,
                trial=packet.trial,
            ),
        ).one()
        if count == 0 and exact is None:
            return False
        if count == 1 and exact is True:
            return True
    except Exception:
        pass
    raise Unconfirmed("No independent confirmation of the sealed order.")
