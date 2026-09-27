"""In-memory RSA/PKCE OIDC provider for the exact task HTTPS origin."""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from html import escape
from urllib.parse import parse_qsl, urlencode

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.responses import HTMLResponse, RedirectResponse, Response

from tools.verification.password_revalidation_cases import ISSUER, MANAGEMENT
from tools.verification.r6_browser_contract import ORIGIN

CLIENT = "r6-synthetic-client"
CLAIM = ORIGIN + "/claims/auth0-session-attestation"
PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin"}
# Seeded existing identities have a prior reset, not a qualified first binding.
RESET_TIME = (
    (datetime.now(UTC) - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
)


def b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


class Identity:
    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.pending = {}
        self.codes = {}
        self.calls = 0

    def transport(self):
        return httpx.MockTransport(self.handle)

    def handle(self, request):
        assert str(request.url).startswith(ISSUER)
        self.calls += 1
        path = request.url.path
        if path == "/.well-known/openid-configuration":
            value = {
                "issuer": ISSUER,
                "authorization_endpoint": ORIGIN + "/__r6/authorize",
                "token_endpoint": ISSUER + "oauth/token",
                "jwks_uri": ISSUER + "jwks",
                "response_types_supported": ["code"],
                "subject_types_supported": ["public"],
                "id_token_signing_alg_values_supported": ["RS256"],
                "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                "code_challenge_methods_supported": ["S256"],
            }
        elif path == "/jwks":
            numbers = self.key.public_key().public_numbers()
            value = {
                "keys": [
                    {
                        "kty": "RSA",
                        "kid": "r6-task",
                        "alg": "RS256",
                        "use": "sig",
                        "n": b64(
                            numbers.n.to_bytes((numbers.n.bit_length() + 7) // 8, "big")
                        ),
                        "e": b64(
                            numbers.e.to_bytes((numbers.e.bit_length() + 7) // 8, "big")
                        ),
                    }
                ]
            }
        elif path == "/oauth/token":
            form = dict(parse_qsl(request.content.decode("ascii")))
            captured = self.codes.pop(form["code"])
            assert (
                b64(hashlib.sha256(form["code_verifier"].encode("ascii")).digest())
                == captured["challenge"]
            )
            assert form["redirect_uri"] == ORIGIN + "/api/v1/auth/callback"
            value = {
                "access_token": "synthetic-r6-access",
                "token_type": "Bearer",
                "id_token": jwt.encode(
                    captured["claims"],
                    self.key,
                    algorithm="RS256",
                    headers={"kid": "r6-task"},
                ),
            }
        else:
            raise AssertionError("Unexpected synthetic OIDC request")
        return httpx.Response(200, json=value)

    def attach(self, app):
        async def begin(request):
            pairs = list(request.query_params.multi_items())
            values = dict(pairs)
            if (
                len(str(request.url.query)) > 4096
                or len(pairs) != len(values)
                or len(self.pending) >= 20
                or values.get("client_id") != CLIENT
                or values.get("redirect_uri") != ORIGIN + "/api/v1/auth/callback"
                or values.get("code_challenge_method") != "S256"
                or any(not values.get(k) for k in ("state", "nonce", "code_challenge"))
            ):
                return Response(status_code=400, headers=PRIVATE)
            handle = secrets.token_urlsafe(24)
            self.pending[handle] = values
            return HTMLResponse(
                '<!doctype html><html lang="en"><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1">'
                "<title>R6 synthetic identity</title>"
                "<h1>Task-only synthetic sign-in</h1>"
                "<p>No real identity provider, email or password is used.</p>"
                '<form method="post" action="/__r6/authorize">'
                '<input type="hidden" name="attempt" value="' + escape(handle) + '">'
                '<button name="account" value="931">'
                "Continue as synthetic account A</button>"
                '<button name="account" value="932">'
                "Continue as synthetic account B</button>"
                '<button name="account" value="cancel">Cancel</button></form></html>',
                headers=PRIVATE,
            )

        async def submit(request):
            if (
                request.url.scheme != "https"
                or request.headers.get("host") != "g18f.localhost"
                or request.headers.get("origin") != ORIGIN
                or request.headers.get("sec-fetch-site") != "same-origin"
            ):
                return Response(status_code=403, headers=PRIVATE)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 1024:
                    return Response(status_code=413, headers=PRIVATE)
            pairs = parse_qsl(body.decode("ascii", errors="replace"))
            form = dict(pairs)
            values = self.pending.pop(form.get("attempt", ""), None)
            if (
                len(pairs) != 2
                or set(form) != {"attempt", "account"}
                or form.get("account") not in {"931", "932", "cancel"}
                or values is None
            ):
                return Response(status_code=400, headers=PRIVATE)
            if form["account"] == "cancel":
                result = {"state": values["state"], "error": "access_denied"}
            else:
                now = int(datetime.now(UTC).timestamp())
                code = secrets.token_urlsafe(24)
                self.codes[code] = {
                    "challenge": values["code_challenge"],
                    "claims": {
                        "iss": ISSUER,
                        "sub": "auth0|r6-" + form["account"],
                        "aud": CLIENT,
                        "iat": now,
                        "auth_time": now,
                        "exp": now + 300,
                        "nonce": values["nonce"],
                        "email": "r6-" + form["account"] + "@example.invalid",
                        "email_verified": True,
                        CLAIM: {
                            "v": 1,
                            "connection_id": "synthetic-connection",
                            "connection_strategy": "auth0",
                            "password_method_present": True,
                        },
                    },
                }
                result = {"state": values["state"], "code": code, "iss": ISSUER}
            return RedirectResponse(
                "/api/v1/auth/callback?" + urlencode(result),
                status_code=303,
                headers=PRIVATE,
            )

        app.add_route("/__r6/authorize", begin, methods=["GET"])
        app.add_route("/__r6/authorize", submit, methods=["POST"])


def management(request):
    assert str(request.url).startswith(ISSUER)
    if request.method == "POST":
        return httpx.Response(
            200,
            json={
                "access_token": "synthetic-r6-management",
                "token_type": "Bearer",
                "expires_in": 86400,
                "scope": "read:users",
            },
        )
    subject = request.url.path.removeprefix("/api/v2/users/")
    assert subject in {"auth0|r6-931", "auth0|r6-932"}
    return httpx.Response(
        200,
        json={
            "user_id": subject,
            "last_password_reset": RESET_TIME,
            "identities": [
                {
                    "provider": "auth0",
                    "connection": MANAGEMENT.connection,
                    "user_id": subject.removeprefix("auth0|"),
                    "isSocial": False,
                }
            ],
        },
    )
