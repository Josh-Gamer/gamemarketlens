"""Exact lookup is distinct from the ordinary combined BFF search route."""

from __future__ import annotations

import asyncio
from dataclasses import FrozenInstanceError
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.authentication.password_revalidation_scope import (
    checking_session,
    protected_session,
)
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
)
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransportTimeoutError,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError

if TYPE_CHECKING:
    from test_game_identity import _CREDENTIALS, FakeIdentityTransport
else:
    from tests.unit.test_game_identity import _CREDENTIALS, FakeIdentityTransport


def test_private_boundary_keeps_source_failures_and_cause_intact() -> None:
    previous = checking_session()
    for failure in (
        IgdbGameProfileSourceError("source_timeout", "bounded", 503),
        IdentityServiceError("identity_timeout", "bounded", 503),
    ):
        cause = IdentityTransportTimeoutError()
        with pytest.raises(type(failure)) as caught:
            with protected_session(uuid4(), uuid4(), bytes(32)):
                raise failure from cause
        assert caught.value is failure and failure.__cause__ is cause
        assert checking_session() == previous
        with pytest.raises(FrozenInstanceError):
            setattr(failure, "status_code", 200)
        assert failure.status_code == 503


class _Exact(FakeIdentityTransport):
    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert query.startswith("where id = 1942;\n")
        assert query.endswith("\nlimit 1;") and "search " not in query
        return await super().query_games(
            client_id, token, query, timeout_seconds=timeout_seconds
        )


@pytest.mark.parametrize("failure", ("none", "token", "query", "revoke"))
def test_single_exact_lookup_and_uncertain_cleanup(failure: str) -> None:
    transport = _Exact()
    if failure != "none":
        setattr(transport, f"{failure}_error", IdentityTransportTimeoutError())
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1942)
    if failure == "none":
        (candidate,) = asyncio.run(service.resolve(request)).data.candidates
        assert candidate.source == "igdb" and candidate.source_game_id == 1942
        assert candidate.requires_confirmation
    else:
        with pytest.raises(IdentityServiceError):
            asyncio.run(service.resolve(request))
        if failure in ("token", "revoke"):
            with pytest.raises(IdentityServiceError) as stopped:
                asyncio.run(service.resolve(request))
            assert stopped.value.category == "identity_cleanup_uncertain"
    assert transport.calls == (
        ["token"] if failure == "token" else ["token", "validate", "query", "revoke"]
    )
