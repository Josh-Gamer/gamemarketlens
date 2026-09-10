from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import urlencode
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_auth_models import (
    BffAuthenticationEnvelope,
    BffAuthorizationStartedData,
    callback_request,
)
from game_market_intel.authentication.oidc_callback import (
    OidcAuthorizationCodeCallbackRequest,
    OidcProviderCallbackError,
    OidcProviderErrorCallbackRequest,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ISSUER, b64
else:
    from tests.integration.test_bff_auth_api import ISSUER, b64

STATE = b64(b"s" * 32)
COOKIE = "t1.bundle01." + b64(b"h" * 32)


def parse(raw: bytes, cookie: str | None = COOKIE) -> object:
    return callback_request(
        raw, transaction_cookie=cookie, issuer=ISSUER, correlation_id=UUID(int=1)
    )


def test_exact_code_and_error_shapes_and_discarded_provider_text() -> None:
    code = parse(
        urlencode({"state": STATE, "code": "synthetic-code", "iss": ISSUER}).encode()
    )
    assert type(code) is OidcAuthorizationCodeCallbackRequest
    error = parse(
        urlencode(
            {
                "state": STATE,
                "error": "novel_error",
                "error_description": "discard me",
                "error_uri": "https://untrusted.invalid/",
            }
        ).encode()
    )
    assert type(error) is OidcProviderErrorCallbackRequest
    assert error.provider_error is OidcProviderCallbackError.OTHER_PROVIDER_REJECTION
    assert "discard" not in repr(error) and "synthetic-code" not in repr(code)
    assert not hasattr(error, "error_uri") and not hasattr(error, "error_description")


@pytest.mark.parametrize(
    "suffix",
    [
        "",
        "&",
        "&&iss=x",
        "&code=second",
        "&%63ode=second",
        "&unknown=x",
        "&bare",
        "&error=access_denied",
        "&iss=https://wrong.invalid",
        "&error_description=x",
        "&iss=%",
        "&iss=%0",
        "&iss=%gg",
        "&iss=%ff",
        "&iss=%00",
        "&iss=%C2%85",
        "&iss=%252f",
        "&iss=one&iss=two",
        "&a=1&b=2&c=3&d=4&e=5",
    ],
    ids=lambda _: "shape",
)
def test_malformed_code_query_is_value_free(suffix: str) -> None:
    raw = ("state=" + STATE + "&code=synthetic" + suffix).encode()
    if not suffix:
        raw = b"state=" + STATE.encode()
    with pytest.raises(ValueError) as error:
        parse(raw)
    assert str(error.value) == "Invalid authentication HTTP input."


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"state=x&code=y",
        b"state=" + b"a" * 43 + b"&code=x",
        b"state=" + STATE.encode() + b"&code=",
        b"state=" + STATE.encode() + b"&code=%22",
        b"state=" + STATE.encode() + b"&code=%5c",
        b"state=" + STATE.encode() + b"&code=" + b"x" * 4097,
        b"x" * 16385,
        b"\xff",
        b"\r",
        b"=x",
        b"state=" + STATE.encode() + b"&error=",
        b"state=" + STATE.encode() + b"&error=" + b"x" * 129,
        b"state=" + STATE.encode() + b"&error=x&error_description=" + b"a" * 1025,
        b"state=" + STATE.encode() + b"&error=x&error_uri=" + b"a" * 2049,
    ],
    ids=lambda _: "boundary",
)
def test_query_boundaries(raw: bytes) -> None:
    with pytest.raises(ValueError, match="^Invalid authentication HTTP input.$"):
        parse(raw)


def test_missing_transaction_and_single_decode() -> None:
    with pytest.raises(ValueError):
        parse(("state=" + STATE + "&code=x").encode(), None)
    result = parse(("state=" + STATE + "&code=%252f").encode())
    assert type(result) is OidcAuthorizationCodeCallbackRequest
    assert result.authorization_code == "%2f"


def test_closed_response_schema_and_redacted_validation() -> None:
    data = BffAuthorizationStartedData(
        authorization_url=ISSUER + "/authorize?state=synthetic"
    )
    assert "state=" not in repr(data)
    assert BffAuthenticationEnvelope(data=data).model_dump()["warnings"] == ()
    for value in [
        "http://wrong.invalid/?a=1",
        ISSUER + "/authorize",
        ISSUER + "/?a=1#fragment",
        "https://user:secret@wrong.invalid/?a=1",
        ISSUER + "/?" + "a" * 4096,
    ]:
        with pytest.raises(ValidationError) as error:
            BffAuthorizationStartedData(authorization_url=value)
        assert value not in str(error.value)
    with pytest.raises(ValidationError):
        BffAuthenticationEnvelope(data=data, **cast(Any, {"extra": True}))
    with pytest.raises((ValidationError, FrozenInstanceError)):
        data.outcome = "authorization_started"
