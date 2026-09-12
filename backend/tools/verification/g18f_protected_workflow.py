"""Task-owned G18F native acceptance resources; never a production launcher.

The TLS probe qualifies only the local browser origin. It does not authenticate
anyone, expose BFF routes, or count as report-workflow acceptance.
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import os
import secrets
import socket
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Protocol
from urllib.parse import parse_qsl, urlencode
from uuid import uuid4

import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from fastapi import FastAPI, Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.staticfiles import StaticFiles

ORIGIN = "https://g18f.localhost:8443"
TASK_PARENT = Path(__file__).resolve().parents[2] / ".pytest_cache" / "g18f-native"


@dataclass(frozen=True)
class TaskTls:
    """Paths refer only to freshly created synthetic task material."""

    directory: Path
    root_certificate: Path
    server_certificate: Path
    server_key: Path
    root_thumbprint: str


def create_task_tls(parent: Path) -> TaskTls:
    """Create a one-day constrained root and leaf without retaining root key."""
    directory = parent / ("run-" + uuid4().hex)
    directory.mkdir(parents=True, exist_ok=False)
    now = datetime.now(UTC)
    root_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    root_name = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "G18F Task Loopback " + uuid4().hex)]
    )
    root = (
        x509.CertificateBuilder()
        .subject_name(root_name)
        .issuer_name(root_name)
        .public_key(root_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.NameConstraints(
                permitted_subtrees=[
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_network("127.0.0.1/32")),
                    x509.IPAddress(ipaddress.ip_network("::1/128")),
                ],
                excluded_subtrees=None,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(root_key.public_key()),
            critical=False,
        )
        .sign(root_key, hashes.SHA256())
    )
    leaf = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")]))
        .issuer_name(root_name)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("g18f.localhost"),
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                    x509.IPAddress(ipaddress.ip_address("::1")),
                ]
            ),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(root_key.public_key()),
            critical=False,
        )
        .sign(root_key, hashes.SHA256())
    )
    root_path = directory / "task-root.cer"
    certificate_path = directory / "task-server.pem"
    key_path = directory / "task-server-key.pem"
    root_path.write_bytes(root.public_bytes(serialization.Encoding.DER))
    certificate_path.write_bytes(
        leaf.public_bytes(serialization.Encoding.PEM)
        + root.public_bytes(serialization.Encoding.PEM)
    )
    key_path.write_bytes(
        leaf_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    thumbprint = root.fingerprint(hashes.SHA1()).hex().upper()
    (directory / "public-tls-manifest.json").write_text(
        json.dumps(
            {
                "purpose": "G18F synthetic task-only TLS qualification",
                "origin": ORIGIN,
                "root_thumbprint": thumbprint,
                "root_subject": root.subject.rfc4514_string(),
                "expires_at": root.not_valid_after_utc.isoformat(),
                "root_private_key_persisted": False,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return TaskTls(directory, root_path, certificate_path, key_path, thumbprint)


_PROBE_HTML = b"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>G18F task TLS qualification</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<body><h1>G18F task TLS qualification</h1>
<p>This task-only probe is not application acceptance.</p>
<p id="secure"></p><script>
document.getElementById("secure").textContent =
  "Secure context: " + window.isSecureContext + "; origin: " + location.origin;
</script></body></html>"""


class _ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(_PROBE_HTML)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(_PROBE_HTML)

    def log_message(self, format: str, *args: object) -> None:
        """Never log browser URLs, headers or material."""


def serve_tls_probe(material: TaskTls) -> None:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(material.server_certificate, material.server_key)
    with HTTPServer(("127.0.0.1", 8443), _ProbeHandler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        server.serve_forever(poll_interval=0.25)


class SyntheticSourceControls(Protocol):
    """Only the existing verifier's synthetic source switches are exposed."""

    age_gate: bool
    wikidata_unavailable: bool
    review_failure_languages: set[str]


def attach_native_routes(
    app: FastAPI,
    codes: dict[str, dict[str, str]],
    sources: SyntheticSourceControls,
    research_clock: list[float],
    frontend: Path,
    *,
    production_static: bool = False,
) -> None:
    """Keep synthetic UI test-owned; Web mode retains production static routes."""
    pending: dict[str, dict[str, str]] = {}
    common_headers = {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'",
    }

    def page(body: str) -> HTMLResponse:
        return HTMLResponse(
            '<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>G18F synthetic acceptance control</title><body>"
            + body
            + "</body></html>",
            # no-referrer makes native form POSTs send Origin: null. Keep the
            # exact HTTPS Origin while excluding authorization paths and queries.
            headers={**common_headers, "Referrer-Policy": "strict-origin"},
        )

    async def bounded_body(request: Request, limit: int) -> bytes | None:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > limit:
                return None
            body.extend(chunk)
        return bytes(body)

    def same_origin(request: Request) -> bool:
        return (
            request.url.scheme == "https"
            and request.headers.get("host") == "g18f.localhost:8443"
            and request.headers.get("origin") == ORIGIN
            and request.headers.get("sec-fetch-site") == "same-origin"
        )

    async def authorize(request: Request) -> Response:
        pairs = list(request.query_params.multi_items())
        values = dict(pairs)
        if (
            len(str(request.url.query)) > 4096
            or len(pairs) != len(values)
            or len(pending) >= 20
            or values.get("client_id") != "report-http-client"
            or values.get("redirect_uri") != ORIGIN + "/api/v1/auth/callback"
            or values.get("response_type") != "code"
            or values.get("code_challenge_method") != "S256"
            or any(
                not values.get(name) for name in ("state", "nonce", "code_challenge")
            )
        ):
            return Response(status_code=400, headers=common_headers)
        handle = secrets.token_urlsafe(24)
        pending[handle] = values
        return page(
            "<h1>Synthetic identity provider</h1>"
            "<p>This task uses synthetic accounts and no real identity provider.</p>"
            '<form method="post" action="/__g18f/authorize">'
            f'<input type="hidden" name="attempt" value="{escape(handle)}">'
            '<button name="account" value="a">Continue as synthetic account A</button>'
            '<button name="account" value="b">Continue as synthetic account B</button>'
            '<button name="account" value="cancel">'
            "Cancel synthetic authorization</button>"
            "</form>"
        )

    async def authorize_submit(request: Request) -> Response:
        if not same_origin(request):
            return Response(status_code=403, headers=common_headers)
        body = await bounded_body(request, 1024)
        if body is None:
            return Response(status_code=400, headers=common_headers)
        pairs = parse_qsl(
            body.decode("ascii", errors="replace"), keep_blank_values=True
        )
        form = dict(pairs)
        values = pending.pop(form.get("attempt", ""), None)
        if (
            len(pairs) != 2
            or set(form) != {"attempt", "account"}
            or form.get("account") not in {"a", "b", "cancel"}
            or values is None
        ):
            return Response(status_code=400, headers=common_headers)
        if form["account"] == "cancel":
            query = {"state": values["state"], "error": "access_denied"}
        else:
            code = secrets.token_urlsafe(24)
            codes[code] = {**values, "subject": "g18f-native-" + form["account"]}
            query = {"state": values["state"], "code": code}
        return RedirectResponse(
            "/api/v1/auth/callback?" + urlencode(query),
            status_code=303,
            headers=common_headers,
        )

    async def controls(request: Request) -> Response:
        if request.method == "POST":
            if not same_origin(request):
                return Response(status_code=403, headers=common_headers)
            body = await bounded_body(request, 128)
            choices = {
                b"scenario=full",
                b"scenario=age",
                b"scenario=partial",
                b"scenario=feedback4",
                b"scenario=feedback2",
            }
            if body not in choices:
                return Response(status_code=400, headers=common_headers)
            sources.age_gate = body == b"scenario=age"
            sources.wikidata_unavailable = body == b"scenario=partial"
            sources.review_failure_languages = (
                {"schinese"}
                if body == b"scenario=feedback4"
                else {"english", "schinese"}
                if body == b"scenario=feedback2"
                else set()
            )
            research_clock[0] += 61.0
        return page(
            "<h1>G18F synthetic source controls</h1>"
            "<p>These settings affect only this task's in-memory synthetic sources.</p>"
            '<form method="post" action="/__g18f/control">'
            '<button name="scenario" value="full">Full synthetic sources</button>'
            '<button name="scenario" value="age">'
            "Require synthetic browser step</button>"
            '<button name="scenario" value="partial">Wikidata unavailable</button>'
            '<button name="scenario" value="feedback4">'
            "One review language unavailable</button>"
            '<button name="scenario" value="feedback2">'
            "Both review languages unavailable</button>"
            '</form><a href="/">Open protected report workspace</a>'
        )

    async def index(request: Request) -> Response:
        del request
        return HTMLResponse(
            (frontend / "index.html").read_bytes(),
            headers={"Cache-Control": "no-store"},
        )

    async def mark(request: Request) -> Response:
        del request
        return Response(
            (frontend / "gmi-mark.svg").read_bytes(),
            media_type="image/svg+xml",
            headers={"Cache-Control": "no-store"},
        )

    app.add_route("/authorize", authorize, methods=["GET"])
    app.add_route("/__g18f/authorize", authorize_submit, methods=["POST"])
    app.add_route("/__g18f/control", controls, methods=["GET", "POST"])
    if not production_static:
        app.add_route("/", index, methods=["GET"])
        app.add_route("/gmi-mark.svg", mark, methods=["GET"])
        app.mount("/assets", StaticFiles(directory=frontend / "assets"))


def existing_task_tls() -> TaskTls:
    """Read only the explicitly selected, owned TLS run; never discover secrets."""
    raw = os.environ.get("GMI_G18F_TLS_DIRECTORY")
    if not raw:
        raise ValueError("An explicit task TLS directory is required.")
    directory = Path(raw).resolve(strict=True)
    if directory.parent != TASK_PARENT.resolve() or not directory.name.startswith(
        "run-"
    ):
        raise ValueError("TLS material must belong to this task.")
    root_path = directory / "task-root.cer"
    certificate_path = directory / "task-server.pem"
    key_path = directory / "task-server-key.pem"
    for path in (root_path, certificate_path, key_path):
        if path.resolve(strict=True).parent != directory:
            raise ValueError("TLS material must remain inside its task directory.")
    root = x509.load_der_x509_certificate(root_path.read_bytes())
    leaf = x509.load_pem_x509_certificate(certificate_path.read_bytes())
    manifest = json.loads((directory / "public-tls-manifest.json").read_text("utf-8"))
    thumbprint = root.fingerprint(hashes.SHA1()).hex().upper()
    if (
        manifest["root_thumbprint"] != thumbprint
        or manifest["origin"] != ORIGIN
        or root.not_valid_after_utc <= datetime.now(UTC)
        or leaf.issuer != root.subject
    ):
        raise ValueError("Task TLS qualification no longer matches.")
    leaf.verify_directly_issued_by(root)
    return TaskTls(directory, root_path, certificate_path, key_path, thumbprint)


async def serve_native(
    app: FastAPI,
    codes: dict[str, dict[str, str]],
    sources: SyntheticSourceControls,
    research_clock: list[float],
    *,
    web_bundle_root: Path | None = None,
) -> None:
    """Serve the actual app with TLS under canonical outbound network guards."""
    material = existing_task_tls()
    repository = Path(__file__).resolve().parents[3]
    frontend = web_bundle_root or repository / "frontend" / "dist"
    if not (frontend / "index.html").is_file():
        raise ValueError("Build the protected frontend before native acceptance.")
    attach_native_routes(
        app,
        codes,
        sources,
        research_clock,
        frontend,
        production_static=web_bundle_root is not None,
    )
    fixture = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    async def fixture_page(request: Request) -> Response:
        del request
        return HTMLResponse(
            (
                repository / "webextension" / "test-fixtures" / "steam-product.html"
            ).read_bytes(),
            headers={"Cache-Control": "no-store"},
        )

    fixture.add_route("/offline-steam-product/1145360", fixture_page, methods=["GET"])
    servers = [
        uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=8443,
                proxy_headers=False,
                access_log=False,
                log_config=None,
                log_level="critical",
                loop="asyncio",
                http="h11",
                ws="none",
                ssl_certfile=str(material.server_certificate),
                ssl_keyfile=str(material.server_key),
                timeout_keep_alive=5,
                timeout_graceful_shutdown=30,
            )
        ),
        uvicorn.Server(
            uvicorn.Config(
                fixture,
                host="127.0.0.1",
                port=4179,
                proxy_headers=False,
                access_log=False,
                log_config=None,
                log_level="critical",
                loop="asyncio",
                http="h11",
                ws="none",
                timeout_keep_alive=5,
                timeout_graceful_shutdown=30,
            )
        ),
    ]
    listeners: list[socket.socket] = []
    stop_file = material.directory / "stop-native"
    if stop_file.exists():
        raise ValueError("This native run has already been stopped.")
    tasks: list[asyncio.Task[None]] = []
    try:
        # Pre-bound loopback sockets need no DNS or outbound connection.
        for server, port in zip(servers, (8443, 4179), strict=True):
            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            listeners.append(listener)
            listener.bind(("127.0.0.1", port))
            tasks.append(asyncio.create_task(server.serve(sockets=[listener])))
        window_seconds = 1800 if web_bundle_root is not None else 3600
        deadline = asyncio.get_running_loop().time() + window_seconds
        announced = False
        while not stop_file.exists() and asyncio.get_running_loop().time() < deadline:
            if any(task.done() for task in tasks):
                raise RuntimeError("Native acceptance server ended unexpectedly.")
            if not announced and all(server.started for server in servers):
                print(
                    "G18F native server ready; acceptance is not yet claimed.",
                    flush=True,
                )
                announced = True
            await asyncio.sleep(0.5)
        if not stop_file.exists():
            raise RuntimeError("Native acceptance time budget expired.")
    finally:
        for server in servers:
            server.should_exit = True
        try:
            outcomes = await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            for listener in listeners:
                listener.close()
            codes.clear()
        if any(isinstance(outcome, BaseException) for outcome in outcomes):
            raise RuntimeError("Native server shutdown failed.") from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--tls-probe", action="store_true")
    mode.add_argument("--native", action="store_true")
    parser.add_argument("--web-bundle-root", type=Path)
    options = parser.parse_args()
    if options.web_bundle_root is not None and not options.native:
        parser.error("A Web bundle requires native mode.")
    if options.native:
        from tools.verification.postgresql_foundation import (
            FoundationVerificationError,
            _summary_lines,
            run_foundation_verification,
            safe_failure_message,
        )

        try:
            existing_task_tls()
            summary = run_foundation_verification(
                native_g18f=True, web_bundle_root=options.web_bundle_root
            )
        except FoundationVerificationError as error:
            print(safe_failure_message(error.category))
            raise SystemExit(1) from None
        except Exception:
            print("G18F native acceptance failed; no private details are emitted.")
            raise SystemExit(1) from None
        for line in _summary_lines(summary):
            print(line)
        print("Native server stopped; browser evidence requires independent review.")
        return
    material = create_task_tls(TASK_PARENT)
    print(
        json.dumps(
            {
                "tls_probe_only": True,
                "origin": ORIGIN,
                "directory": str(material.directory),
                "root_thumbprint": material.root_thumbprint,
            }
        ),
        flush=True,
    )
    serve_tls_probe(material)


if __name__ == "__main__":
    main()
