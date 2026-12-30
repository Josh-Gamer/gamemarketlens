"""Fixed transport for one enrolled, exclusive Windows game lookup.

The long-lived service has no generic maintenance exception. A short-lived
sender is constructed only at an independently confirmed handoff. No response
body, token, provider identifier or transport exception goes to the journal.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from time import monotonic, monotonic_ns

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.password_revalidation_scope import (
    check_deadline,
    execution_deadline,
)
from game_market_intel.identity import service
from game_market_intel.identity.igdb import build_igdb_query, project_igdb_candidates
from game_market_intel.identity.models import (
    IdentityCandidate,
    IgdbIdIdentityRequest,
    NameIdentityRequest,
)
from game_market_intel.identity.transport import (
    GAMES_RESPONSE_BYTES,
    TOKEN_RESPONSE_BYTES,
    VALIDATE_RESPONSE_BYTES,
    HttpxIgdbIdentityTransport,
    IdentityHttpResponse,
    IdentityStage,
)
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_authentication import Phase, Send
from game_market_intel.services.experiment_availability import Review
from game_market_intel.services.experiment_turn import Snapshot, Turn, Unconfirmed

from .bff_http_common import await_owned
from .bff_lookup_register import Register
from .bff_provider_query import GameRead, Projection

_STAGES: dict[Send, IdentityStage] = {
    "issuing": "token",
    "validating": "validate",
    "querying": "games",
    "revoking": "revoke",
}


@dataclass(frozen=True, repr=False)
class Grant:
    value: bytes
    lifetime: int
    received: int
    elapsed_ms: int | None = None


def grant(reply: IdentityHttpResponse) -> Grant:
    service._validate_response_bytes(reply, TOKEN_RESPONSE_BYTES)
    if reply.status_code != 200:
        raise Unconfirmed()
    payload = service._json_payload(reply)
    token = service._validate_token_payload(payload)
    return Grant(token.encode("ascii"), payload["expires_in"], len(reply.body))


def validated(reply: IdentityHttpResponse, client: str) -> int:
    service._validate_response_bytes(reply, VALIDATE_RESPONSE_BYTES)
    if reply.status_code != 200:
        raise Unconfirmed()
    payload = service._json_payload(reply)
    service._validate_validation_payload(payload, client)
    if payload.get("scopes"):
        raise Unconfirmed()
    return int(payload["expires_in"])


def matched(
    reply: IdentityHttpResponse, subject: int, title: str, instant: datetime
) -> bool:
    """Check raw type and independent identity. Do not upgrade the projection."""
    service._validate_response_bytes(reply, GAMES_RESPONSE_BYTES)
    if reply.status_code != 200:
        return False
    payload = service._json_payload(reply)
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=subject)
    rows = project_igdb_candidates(
        payload, request, evaluation_instant=instant.timestamp()
    )
    if len(rows) != 1:
        return False
    row = rows[0]
    return (
        row.source_game_id == subject
        and row.canonical_title == title
        and payload[0].get("game_type", {}).get("type") == "Main Game"
        and "PC (Microsoft Windows)" in row.platforms
        and not any(row.version_or_parent_context.model_dump().values())
    )


def name_pin(search: NameIdentityRequest) -> str:
    return digest(["ordinary-name-search-v1", search.model_dump(mode="json")])


def discovery(
    reply: IdentityHttpResponse, search: NameIdentityRequest, instant: datetime
) -> tuple[IdentityCandidate, ...]:
    service._validate_response_bytes(reply, GAMES_RESPONSE_BYTES)
    if reply.status_code != 200:
        raise Unconfirmed()
    from .bff_standing_delivery import observe_native

    payload = service._json_payload(reply)
    rows = project_igdb_candidates(
        payload, search, evaluation_instant=instant.timestamp()
    )
    observe_native(search.game_name, payload)
    return rows


def name_result_ids(
    operation: str, query: str, pairs: tuple[tuple[int, str], ...]
) -> str:
    """Preserve the v1 ordered JSON arrays in both projection and readback."""
    return digest(["igdb-name-result-v1", operation, query, pairs])


def result_pin(
    operation: str, query: str, candidates: tuple[IdentityCandidate, ...]
) -> str:
    pairs = tuple((row.source_game_id, row.candidate_id) for row in candidates)
    return name_result_ids(operation, query, pairs)


@dataclass(frozen=True, repr=False)
class Exchange:
    register: Register
    review: Review
    client: str
    search: NameIdentityRequest | None = None
    product: GameRead | None = None
    measures: dict[Send, CollectionObservation] = field(
        default_factory=dict, init=False
    )

    def _turn(self, received: int | None = None) -> Turn:
        manifest = self.register.store.manifest
        observation = None
        if received is not None and manifest.clearance.decision.use in (
            "discovery",
            "reference",
        ):
            # Each process only sees its own sends, except for the accepted
            # grant's timing metadata forwarded to the cleanup process.
            if len(self.measures) != 1:
                raise Unconfirmed()
            _, observation = self.measures.popitem()
            if observation.received_bytes != received:
                raise Unconfirmed()
        return Turn(
            replace(self.register, received=received, observation=observation),
            manifest.assignment,
            self.review,
            manifest.clearance,
        )

    def read(self) -> Snapshot:
        return self.register.read(self.register.store.manifest.order.application)

    def proof(self, phase: Phase, received: int | None = None) -> str:
        order = self.register.store.manifest.order
        return digest(["lookup-stage-v1", order.clearance, phase, received])

    def record(
        self,
        phase: Phase,
        received: int | None = None,
        lifetime: int | None = None,
        *,
        candidates: tuple[IdentityCandidate, ...] | None = None,
        projected: Projection | None = None,
    ) -> Snapshot:
        snapshot = self.read()
        end = None
        if lifetime is not None:
            if type(lifetime) is not int or lifetime <= 0:
                raise Unconfirmed()
            # Use the earlier request marker, never a later observation time.
            prior = snapshot.journal.events
            end = min(
                prior[-1].at + timedelta(seconds=lifetime),
                self.register.store.manifest.order.deadline,
                *(row.valid_until for row in prior if row.valid_until is not None),
            )
        proof = self.proof(phase, received)
        if projected is not None:
            if phase != "observed" or self.product is None or candidates is not None:
                raise Unconfirmed()
            proof = self.product.receipt(
                self.register.store.manifest.order.operation, projected
            )
        elif phase == "observed" and self.product is not None:
            raise Unconfirmed()
        elif phase == "observed" and self.search is not None:
            if candidates is None:
                raise Unconfirmed()
            order = self.register.store.manifest.order
            proof = result_pin(order.operation, name_pin(self.search), candidates)
        elif candidates is not None:
            raise Unconfirmed()
        return self._turn(received).record(snapshot.key, phase, proof, until=end)

    def send(
        self,
        phase: Send,
        value: str,
        *,
        active: Callable[[], bool],
        receive: Callable[[IdentityHttpResponse], None],
    ) -> None:
        """Keep the live reply for cleanup even if releasing the fence fails."""
        manifest = self.register.store.manifest
        assignment = manifest.assignment
        stage = _STAGES[phase]
        turn = self._turn()
        subject = manifest.order.subject
        query = ""
        decision = manifest.clearance.decision
        product = self.product
        if phase != "revoking":
            if product is not None:
                if (
                    self.search is not None
                    or product.game != subject
                    or product.purpose != decision.purpose
                    or product.request != manifest.order.request
                    or product.key != decision.identity_proof
                ):
                    raise Unconfirmed()
                query = product.query
            elif decision.feature != "lookup":
                raise Unconfirmed()
            elif self.search is not None:
                if (
                    subject is not None
                    or name_pin(self.search)
                    != manifest.clearance.decision.identity_proof
                ):
                    raise Unconfirmed()
                query = build_igdb_query(self.search)
            elif subject is not None:
                lookup = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=subject)
                query = (
                    f"where id = {lookup.igdb_id};\n"
                    "fields id,name,game_type.type,platforms.name,version_title,"
                    "version_parent.name,parent_game.name;\nlimit 1;"
                )
            else:
                raise Unconfirmed()

        def ready() -> None:
            if assignment.ticket.binding.feature != decision.feature or (
                phase != "revoking"
                and (
                    not igdb_maintenance.issuance.matches(assignment.generation)
                    or not active()
                )
            ):
                raise Unconfirmed()

        async def network(end: float) -> None:
            used = False

            class Handoff(HttpxIgdbIdentityTransport):
                _identity_encoding = product is not None

                def _limit(self, expected: IdentityStage) -> int:
                    if expected == "games" and product is not None:
                        return product.cap
                    return super()._limit(expected)

                def _check_stage(self, expected: IdentityStage) -> None:
                    nonlocal used
                    if used or expected != stage:
                        raise Unconfirmed()
                    used = True
                    if not check_image:
                        ready()

            check_image = (
                product is not None
                and product.purpose == "image"
                and phase != "revoking"
            )
            checked = False

            async def before_image_request(_: object) -> None:
                nonlocal checked
                if not used or checked:
                    raise Unconfirmed()
                checked = True
                # Check after client setup. Join the session's own Runner
                # inside the original handoff, even on cancellation.
                loop = asyncio.get_running_loop()
                cutoff = check_deadline(end - loop.time())
                if monotonic() >= cutoff or loop.time() >= end:
                    raise Unconfirmed()
                with execution_deadline(cutoff):
                    await await_owned(lambda: asyncio.to_thread(ready))
                if (
                    monotonic() >= cutoff
                    or loop.time() >= end
                    or not igdb_maintenance.issuance.matches(assignment.generation)
                ):
                    raise Unconfirmed()

            wire = (
                Handoff(on_request=before_image_request) if check_image else Handoff()
            )
            started = monotonic_ns()
            if phase == "issuing":
                reply = await wire.acquire_app_token(
                    self.client, value, timeout_seconds=service.TOKEN_TIMEOUT_SECONDS
                )
            elif phase == "validating":
                reply = await wire.validate_app_token(
                    value, timeout_seconds=service.VALIDATE_TIMEOUT_SECONDS
                )
            elif phase == "querying":
                reply = await wire.query_games(
                    self.client,
                    value,
                    query,
                    timeout_seconds=service.GAMES_TIMEOUT_SECONDS,
                )
            else:
                reply = await wire.revoke_app_token(
                    self.client, value, timeout_seconds=service.REVOKE_TIMEOUT_SECONDS
                )
            receive(reply)
            if decision.use in ("discovery", "reference"):
                self.measures[phase] = CollectionObservation(
                    status_code=reply.status_code,
                    received_bytes=len(reply.body),
                    body_complete=True,
                    elapsed_ms=(monotonic_ns() - started) // 1_000_000,
                )

        async def send_once() -> None:
            # Cap the entire stream, including slow chunks. Database time is
            # charged separately by the outer turn and the parent deadline.
            seconds = {
                "issuing": service.TOKEN_TIMEOUT_SECONDS,
                "validating": service.VALIDATE_TIMEOUT_SECONDS,
                "querying": service.GAMES_TIMEOUT_SECONDS,
                "revoking": service.REVOKE_TIMEOUT_SECONDS,
            }[phase]
            end = asyncio.get_running_loop().time() + seconds
            async with asyncio.timeout_at(end):
                await network(end)

        ready()
        before = self.read()
        try:
            asyncio.run(turn.perform(before.key, phase, self.proof(phase), send_once))
            return
        except (Exception, asyncio.CancelledError):
            pass
        raise Unconfirmed()
