"""Install SC172 failure custody only on the verified cloud Worker path."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from game_market_intel.authentication.business_session import current_authorization

from .experiment_panel_audit import FailureAudit, SealedId
from .experiment_panel_wire import BlindResponses

if TYPE_CHECKING:
    from .experiment_bridge import Bridge
    from .experiment_panel_queue import Pickup
    from .experiment_panel_runtime import PanelGrant
    from .experiment_supervisor import Client
    from .experiment_transmission import Transport


def audited_client(
    client: Client,
    bridge: Bridge,
    grant: PanelGrant,
    item: Pickup,
    *,
    stopped: Callable[[], bool],
) -> Client:
    """Use a separate short transaction after HTTP failure and before reconciliation."""
    start = item.start
    scope = bridge.approval.scope
    if (
        not grant.renewed
        or grant.preview is not None
        or grant.receipt is None
        or grant.audit_public is None
        or grant.ticket != start.ticket
        or not grant.accepts_profile(replacement=False, execution=True)
        or start.registration != grant.seal
        or grant.study != scope.study
        or grant.owner != start.proof.owner
        or grant.owner != scope.owner
        or grant.seal != scope.seal
        or grant.release != scope.release
        or start.release != grant.release
    ):
        raise PermissionError("Different audit grant.")

    def local_check() -> None:
        # No network access in the HTTP hook or nested transaction while the
        # relay holds the session lock. The SQL command checks live authority.
        proof = current_authorization()
        if (
            stopped()
            or proof is None
            or proof.owner != grant.owner
            or proof.session != start.proof.session
            or proof.credential_digest != start.proof.credential_digest
            or proof.admission_deadline != start.until
        ):
            raise PermissionError("Missing audit session.")
        bridge.authorize()
        start.require(bridge.clock())

    def check() -> None:
        local_check()
        bridge.current()
        local_check()

    def write(sealed: SealedId) -> None:
        bind = sealed.binding
        check()
        if bind.ticket != grant.ticket or len(sealed.ciphertext) != 384:
            raise PermissionError("Invalid failure record.")
        with bridge.factory(grant.owner) as tx:
            recorded = tx.evaluation.apply(
                scope,
                "panel_failure",
                (
                    bind.ticket,
                    item.binding,
                    bind.operation,
                    bind.contact,
                    bind.attempt,
                    bind.fingerprint,
                    sealed.ciphertext,
                ),
            )
            if recorded is not True:
                raise PermissionError("Unconfirmed audit delivery.")
            local_check()
            tx.commit()

    audit = FailureAudit(
        grant.ticket,
        grant.audit_public,
        min(grant.deadline, start.until, item.ticket_deadline),
        bridge.clock,
        write,
        authorize=local_check,
    )

    @contextmanager
    def bound() -> Iterator[Transport]:
        check()
        with client() as transport:
            if not isinstance(transport, BlindResponses):
                raise PermissionError("Dedicated transport required.")
            transport.audit_failures(audit)
            yield transport

    return bound
