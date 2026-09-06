"""Deterministic offline Auth0 Action renderer; no application composition."""

from __future__ import annotations

import json as _json
from pathlib import Path as _Path

from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration as _Profile,
)

__all__ = ("render_auth0_post_login_action",)


def render_auth0_post_login_action(*, profile: _Profile) -> bytes:
    """Return complete deployment-shaped bytes from the fixed sibling source."""
    try:
        if type(profile) is not _Profile:
            raise ValueError
        checked = _Profile(
            client_identity=profile.client_identity,
            connection_id=profile.connection_id,
            connection_name=profile.connection_name,
            attestation_claim_name=profile.attestation_claim_name,
        )
        configuration = _json.dumps(
            {
                "client_identity": checked.client_identity,
                "connection_id": checked.connection_id,
                "connection_name": checked.connection_name,
                "attestation_claim_name": checked.attestation_claim_name,
            },
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=False,
        ).encode("ascii", "strict")
        body = _Path(__file__).with_suffix(".cjs").read_bytes()
        body.decode("utf-8", "strict")
        if (
            body.startswith(b"\xef\xbb\xbf")
            or b"\r" in body
            or not body.endswith(b"\n")
            or body.endswith(b"\n\n")
        ):
            raise ValueError
        result = (
            b"// GMI Auth0 Action contract v1; runtime=node22; trigger=post-login/v3\n"
            b'"use strict";\n'
            b"const GMI_AUTH0_PROFILE = Object.freeze(" + configuration + b");\n" + body
        )
        if len(result) > 65_536:
            raise ValueError
        return result
    except Exception:
        raise ValueError("Auth0 Action rendering failed.") from None
