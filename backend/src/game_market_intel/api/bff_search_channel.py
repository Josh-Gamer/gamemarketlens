"""Short-lived operator evidence handoff on an explicitly held Render boot."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import Connection, Engine, text
from sqlalchemy.orm import Session

from game_market_intel import igdb_maintenance
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRODUCT,
)
from game_market_intel.storage.postgresql.search_catalog import (
    CONTRACT as CONTRACT,
)

from .bff_joint_config import JointKeySource
from .bff_lookup_host import Host
from .bff_lookup_keeper import check_admission
from .bff_search_admission import Gate, Key, Offer
from .bff_study_config import RELEASE


def witness(item: Offer) -> str:
    """Never persist search text, client input, login proof or executor keys."""
    if (
        Offer.model_validate_json(item.model_dump_json()) != item
        or item.evidence.manifest.clearance.joint is not None
    ):
        raise Unconfirmed()
    data = item.model_dump_json(exclude={"evidence": {"title", "search", "product"}})
    if len(data.encode()) > 98304 or item.evidence.product is not None:
        raise Unconfirmed()
    return data


def register_observation(
    connection: Connection,
    item: Offer,
    *,
    command: UUID,
    previous: UUID,
    result: str,
    approved_sha256: str,
) -> None:
    """Only the independent operator can offer the exact reviewed projection.

    The caller owns the transaction, independent readback and predecessor match.
    Never forward caller-supplied JSON or persist an unchecked nested object.
    """
    if type(item) is not Offer or not connection.in_transaction():
        raise Unconfirmed()
    try:
        checked = Offer.model_validate_json(item.model_dump_json())
        checked.evidence.manifest.verify()
        wire = witness(checked)
    except Exception:
        raise Unconfirmed() from None
    order = checked.evidence.manifest.order
    decision = checked.evidence.manifest.clearance.decision
    if (
        checked != item
        or not command.int
        or not previous.int
        or re.fullmatch("[0-9a-f]{64}", result) is None
        or result == "0" * 64
        or sha256(wire.encode()).hexdigest() != approved_sha256
        or checked.window.authorization != checked.sequence.key
        or checked.sequence.names[checked.ordinal - 1] != decision.identity_proof
        or checked.sequence.decision != decision.acceptance
        or checked.window.permission != decision.permission
        or order.deadline != decision.until
    ):
        raise Unconfirmed()
    saved = connection.scalar(
        text(
            "SELECT gmi.provider_search_offer("
            ":command,:scope,:ordinal,:previous,:result,:pin,:wire)"
        ),
        dict(
            command=command,
            scope=decision.permission,
            ordinal=checked.ordinal,
            previous=previous,
            result=result,
            pin=approved_sha256,
            wire=wire,
        ),
    )
    if saved is not True:
        raise Unconfirmed()


@dataclass(frozen=True, repr=False)
class Channel:
    engine: Engine
    fence: str

    def _call(self, key: Key, take: bool, guard: Connection | None = None) -> str:
        if (
            current_authorization() != key.proof
            or not igdb_maintenance.issuance.matches(self.fence)
        ):
            raise Unconfirmed()
        with Session(guard or self.engine) as session, session.begin():
            if (
                guard is not None
                and session.scalar(text("SELECT pg_try_advisory_lock_shared(18413,16)"))
                is not True
            ):
                raise Unconfirmed()
            bind_transaction_authorization(session, key.proof.owner)
            value = session.scalar(
                text(
                    "SELECT gmi.provider_search_claim("
                    ":owner,:trial,:build,:fence,:parent,:request,:name,:take)"
                ),
                dict(
                    owner=key.proof.owner,
                    trial=key.trial,
                    build=key.build,
                    fence=self.fence,
                    parent=key.operation,
                    request=key.draw,
                    name=key.name,
                    take=take,
                ),
            )
            if type(value) is not str or len(value.encode()) > 98304:
                raise Unconfirmed()
        return value

    def take(self, key: Key) -> Offer:
        raw = self._call(key, True)
        item = json.loads(raw)
        item["evidence"].update(
            search=key.search.model_dump(mode="json"), title=key.search.game_name
        )
        result = Offer.model_validate_json(json.dumps(item))
        if witness(result) != raw:
            raise Unconfirmed()
        return result

    def current(self, key: Key) -> bool:
        return self._call(key, False) == "current"

    @contextmanager
    def barrier(self, key: Key) -> Iterator[None]:
        """Order one companion dispatch against scope and draw withdrawal."""
        with self.engine.connect() as c:
            c.detach()
            if self._call(key, False, c) != "current" or c.in_transaction():
                raise Unconfirmed()
            # Keep only the session lock. Closing the backend releases it on
            # normal return, cancellation, or a failed HTTP exchange.
            yield


def serial_boot(
    profiles: set[str],
    trial: UUID,
    keys: JointKeySource,
    engine: Engine,
    authenticated: SecretStr,
) -> Gate | None:
    hold = igdb_maintenance.issuance
    audience = hold.audience()
    if audience is None:
        return None
    build = keys.source.get(RELEASE, "")
    fence = hold.reference()
    if (
        profiles not in ({CONTRACT}, {PRODUCT})
        or fence is None
        or not trial.int
        or type(build) is not str
        or re.fullmatch("[0-9a-f]{40}", build) is None
        or not keys.configured("igdb")
        or engine.echo
        or not engine.hide_parameters
    ):
        raise Unconfirmed()
    check_admission(authenticated)
    (contract,) = profiles
    host = Host(trial, build, keys, engine, authenticated, contract=contract)
    channel = Channel(engine, fence)
    gate = Gate(host, channel.take, channel.current, audience, channel.barrier)
    pin = digest(["serial-search-boot-v1", fence, audience, build, str(trial)])
    print(json.dumps({"event": "serial_name_boot", "pin": pin}), flush=True)
    return gate
