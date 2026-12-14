"""An interrupted observation never authorizes business or a second cleanup."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

import pytest

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
)
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    from test_game_identity import _CREDENTIALS, FakeIdentityTransport
    from test_research_trial_transport import Admission
else:
    from tests.unit.test_game_identity import _CREDENTIALS, FakeIdentityTransport
    from tests.unit.test_research_trial_transport import Admission


class Interrupted(Admission):
    def __init__(self, fault: str) -> None:
        super().__init__()
        self.fault = fault
        self.observations = 0
        self.cleanups = 0

    def discovery(self, *args: Any, **values: Any) -> dict[str, Any]:
        result = super().discovery(*args, **values)
        if args[2] == "permit" and values["key"] == "revoke":
            self.cleanups += 1
            if self.fault == "not-stored":
                raise JointStop("internal_contract")
        if args[2] == "observe":
            self.observations += 1
            if self.observations == 1:
                if self.fault == "cancel":
                    raise asyncio.CancelledError
                raise JointStop("dispatch_unknown")
            if self.fault == "cleanup-ack":
                raise JointStop("dispatch_unknown")
        return result


@pytest.mark.parametrize(
    "fault", ["cancel", "lost-ack", "not-stored", "cleanup-ack", "malformed"]
)
def test_received_token_survives_only_until_a_permitted_cleanup(fault: str) -> None:
    async def check() -> None:
        raw = FakeIdentityTransport()
        db = Interrupted(fault)
        if fault == "malformed":
            raw.token_response = IdentityHttpResponse(
                200, "application/json", "2", b"{}"
            )
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, db),
            uuid4(),
            raw,
            isolate_provider_failures=True,
        )
        service = IdentityResolverService(transport, _CREDENTIALS)
        request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1942)
        await transport.begin()
        if fault == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await service.resolve(request)
        else:
            with pytest.raises(IdentityServiceError):
                await service.resolve(request)
        permitted = fault not in ("malformed", "not-stored")
        assert raw.calls == (["token", "revoke"] if permitted else ["token"])
        assert db.cleanups == int(fault != "malformed")
        assert db.observations == 1 + int(permitted)
        assert transport.failed and transport.failure is not None
        assert transport.revoked == (fault in ("cancel", "lost-ack"))
        assert all(v is not raw.token_response for v in vars(transport).values())
        with pytest.raises(IdentityServiceError) as latched:
            await service.resolve(request)
        assert latched.value.category == "identity_cleanup_uncertain"
        assert len(raw.calls) == 1 + int(permitted)
        assert "access_token" not in repr(db.calls)
        if transport.revoked:
            await transport.close()
        else:
            with pytest.raises(JointStop):
                await transport.close()
        assert transport.failure.__traceback__ is None
        assert db.calls[-1] == ("close", {"failed": True})
        assert transport.failure.__context__ is None

    asyncio.run(check())


@pytest.mark.parametrize("status", [400, 401, 403, 429, 500, 503, 200])
def test_unconfirmed_revoke_never_records_a_successful_observation(status: int) -> None:
    async def check() -> None:
        raw = FakeIdentityTransport()
        raw.revoke_response = IdentityHttpResponse(
            status, "application/json", "invalid" if status == 200 else "2", b"{}"
        )
        db = Admission()
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, db),
            uuid4(),
            raw,
            isolate_provider_failures=True,
        )
        await transport.begin()
        service = IdentityResolverService(transport, _CREDENTIALS)
        request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1942)
        with pytest.raises(IdentityServiceError) as error:
            await service.resolve(request)
        assert error.value.category == "identity_cleanup_uncertain"
        assert raw.calls == ["token", "validate", "query", "revoke"]
        assert transport.failed and not transport.revoked
        assert db.calls[-2][1]["key"] == "revoke"
        assert db.calls[-1] == ("finish", {"permit": db.calls[-2][1]["permit"]})
        with pytest.raises(JointStop):
            await transport.close()
        assert db.calls[-1] == ("close", {"failed": True})
        assert len(raw.calls) == 4

    asyncio.run(check())
