"""Fresh-auth decoration applies to every existing issuance intent."""

from typing import TYPE_CHECKING

import pytest

from game_market_intel.authentication.auth0_profile import (
    adapt_auth0_authorization_request,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome as Outcome,
)

if TYPE_CHECKING:
    from test_auth0_profile import _generic, _intent, _profile
else:
    from tests.unit.test_auth0_profile import _generic, _intent, _profile


@pytest.mark.parametrize(
    "kind,controlled",
    [
        ("sign_in", False),
        ("sign_up", False),
        ("sign_up", True),
    ],
)
@pytest.mark.parametrize("candidate", [False, True])
def test_all_issuance_intents_preserve_binding_and_only_candidate_requests_max_age(
    kind: str,
    controlled: bool,
    candidate: bool,
) -> None:
    intent = _intent(kind)
    generic = _generic(intent)
    result = adapt_auth0_authorization_request(
        profile=_profile(),
        generic_result=generic,
        initiation_intent=intent,
        controlled_account_activation=controlled,
        fresh_authentication=candidate,
    )
    assert result.outcome is Outcome.AVAILABLE
    assert result.redirect_intent is not None and generic.redirect_intent is not None
    pairs = result.redirect_intent.parameters
    assert pairs[-8:] == generic.redirect_intent.parameters
    assert pairs.count(("max_age", "0")) == int(candidate)
    assert dict(pairs).get("screen_hint") == (
        "signup" if kind == "sign_up" and not controlled else None
    )
    assert dict(pairs).get("prompt") == ("login" if kind == "sign_up" else None)
