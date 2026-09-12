"""Synthetic-only native TLS resource contract, without installing trust."""

from __future__ import annotations

import ipaddress
import re
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tools.verification.g18f_protected_workflow import (
    ORIGIN,
    attach_native_routes,
    create_task_tls,
)


def test_fresh_task_tls_is_loopback_constrained_and_never_persists_root_key(
    tmp_path: Path,
) -> None:
    material = create_task_tls(tmp_path)
    root = x509.load_der_x509_certificate(material.root_certificate.read_bytes())
    leaf = x509.load_pem_x509_certificate(material.server_certificate.read_bytes())
    assert (
        root.extensions.get_extension_for_class(x509.BasicConstraints).value.path_length
        == 0
    )
    constraints = root.extensions.get_extension_for_class(x509.NameConstraints)
    assert constraints.critical
    assert constraints.value.permitted_subtrees == [
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.ip_network("127.0.0.1/32")),
        x509.IPAddress(ipaddress.ip_network("::1/128")),
    ]
    assert (
        leaf.extensions.get_extension_for_class(x509.BasicConstraints).value.ca is False
    )
    assert leaf.not_valid_after_utc - leaf.not_valid_before_utc <= timedelta(
        days=1, minutes=5
    )
    leaf.verify_directly_issued_by(root)
    assert leaf.issuer == root.subject
    names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert x509.DNSName("g18f.localhost") in names
    key = serialization.load_pem_private_key(
        material.server_key.read_bytes(), password=None
    )
    assert isinstance(key, rsa.RSAPrivateKey)
    public_key = leaf.public_key()
    assert isinstance(public_key, rsa.RSAPublicKey)
    assert key.public_key().public_numbers() == public_key.public_numbers()
    assert {path.name for path in material.directory.iterdir()} == {
        "task-root.cer",
        "task-server.pem",
        "task-server-key.pem",
        "public-tls-manifest.json",
    }
    other = create_task_tls(tmp_path)
    assert other.directory != material.directory
    assert material.root_thumbprint != other.root_thumbprint


class _Sources:
    age_gate = False
    wikidata_unavailable = False

    def __init__(self) -> None:
        self.review_failure_languages: set[str] = set()


def _native_client(
    tmp_path: Path,
) -> tuple[TestClient, dict[str, dict[str, str]], _Sources, list[float]]:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>Protected build</h1>", encoding="utf-8")
    (tmp_path / "gmi-mark.svg").write_text("<svg/>", encoding="utf-8")
    app = FastAPI()
    codes: dict[str, dict[str, str]] = {}
    sources, clock = _Sources(), [100.0]
    attach_native_routes(app, codes, sources, clock, tmp_path)
    return TestClient(app, base_url=ORIGIN), codes, sources, clock


def _authorization() -> dict[str, str]:
    return {
        "client_id": "report-http-client",
        "redirect_uri": ORIGIN + "/api/v1/auth/callback",
        "response_type": "code",
        "code_challenge_method": "S256",
        "state": "synthetic-state",
        "nonce": "synthetic-nonce",
        "code_challenge": "synthetic-challenge",
    }


_HEADERS = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}


@pytest.mark.parametrize("account", ["a", "b", "cancel"])
def test_native_authorization_preserves_callback_and_single_use_attempt(
    tmp_path: Path, account: str
) -> None:
    client, codes, _, _ = _native_client(tmp_path)
    with client:
        response = client.get("/authorize", params=_authorization())
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        # Native form POSTs must retain Origin without forwarding the auth query.
        assert response.headers["referrer-policy"] == "strict-origin"
        handle = re.search(r'name="attempt" value="([^"]+)"', response.text)
        assert handle is not None
        form = {"attempt": handle.group(1), "account": account}
        completed = client.post(
            "/__g18f/authorize", data=form, headers=_HEADERS, follow_redirects=False
        )
        assert completed.status_code == 303
        assert completed.headers["referrer-policy"] == "no-referrer"
        location = urlsplit(completed.headers["location"])
        assert location.path == "/api/v1/auth/callback"
        assert not location.netloc
        query = parse_qs(location.query)
        assert query["state"] == ["synthetic-state"]
        assert "set-cookie" not in completed.headers
        if account == "cancel":
            assert query == {"state": ["synthetic-state"], "error": ["access_denied"]}
            assert codes == {}
        else:
            assert set(query) == {"state", "code"}
            assert codes[query["code"][0]] == {
                **_authorization(),
                "subject": "g18f-native-" + account,
            }
        assert (
            client.post("/__g18f/authorize", data=form, headers=_HEADERS).status_code
            == 400
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("client_id", "foreign-client"),
        ("redirect_uri", "https://foreign.invalid/callback"),
        ("response_type", "token"),
        ("code_challenge_method", "plain"),
        ("state", ""),
        ("nonce", ""),
        ("code_challenge", ""),
    ],
)
def test_native_authorization_rejects_non_task_requests(
    tmp_path: Path, field: str, value: str
) -> None:
    client, codes, _, _ = _native_client(tmp_path)
    with client:
        params = {**_authorization(), field: value}
        assert client.get("/authorize", params=params).status_code == 400
        assert codes == {}


@pytest.mark.parametrize("path", ["/__g18f/authorize", "/__g18f/control"])
def test_native_mutations_require_exact_https_origin_and_bounded_body(
    tmp_path: Path, path: str
) -> None:
    client, codes, sources, clock = _native_client(tmp_path)
    with client:
        for headers in (
            {},
            {**_HEADERS, "Origin": "null"},
            {**_HEADERS, "Origin": "https://127.0.0.1:8444"},
            {**_HEADERS, "Sec-Fetch-Site": "cross-site"},
            {**_HEADERS, "Host": "localhost:8443"},
        ):
            assert (
                client.post(path, content=b"scenario=age", headers=headers).status_code
                == 403
            )
        assert (
            client.post(path, content=b"x" * 2048, headers=_HEADERS).status_code == 400
        )
        assert (
            client.post(path, content=b"unexpected=field", headers=_HEADERS).status_code
            == 400
        )
        assert codes == {}
        assert not sources.age_gate
        assert clock == [100.0]


@pytest.mark.parametrize(
    ("scenario", "age", "partial", "languages"),
    [
        ("full", False, False, set()),
        ("age", True, False, set()),
        ("partial", False, True, set()),
        ("feedback4", False, False, {"schinese"}),
        ("feedback2", False, False, {"english", "schinese"}),
    ],
)
def test_native_controls_only_change_existing_synthetic_source_switches(
    tmp_path: Path, scenario: str, age: bool, partial: bool, languages: set[str]
) -> None:
    client, codes, sources, clock = _native_client(tmp_path)
    with client:
        response = client.post(
            "/__g18f/control",
            content=("scenario=" + scenario).encode("ascii"),
            headers=_HEADERS,
        )
        assert response.status_code == 200
        assert response.headers["referrer-policy"] == "strict-origin"
        assert sources.age_gate is age
        assert sources.wikidata_unavailable is partial
        assert sources.review_failure_languages == languages
        assert clock == [161.0]
        assert codes == {}
        assert client.get("/").text == "<h1>Protected build</h1>"
        mark = client.get("/gmi-mark.svg")
        assert mark.content == b"<svg/>"
        assert mark.headers["content-type"] == "image/svg+xml"
        assert client.get("/other.svg").status_code == 404
        # The fixture leaves authentication and research APIs to the original BFF.
        assert client.get("/api/v1/session").status_code == 404


def test_web_native_routes_preserve_production_static_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from game_market_intel.api.protected_web_app import create_protected_web_app

    if TYPE_CHECKING:
        from test_bff_application_config import synthetic_configuration
        from test_bff_application_resources import ResourceProbe
        from test_web_bundle import PRIMARY, write_bundle
    else:
        from tests.unit.test_bff_application_config import synthetic_configuration
        from tests.unit.test_bff_application_resources import ResourceProbe
        from tests.unit.test_web_bundle import PRIMARY, write_bundle

    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(
        {**synthetic_configuration(), "GMI_WEB_BUNDLE_ROOT": str(tmp_path)},
        factories=probe.factories(),
    )
    original_routes = tuple(app.routes)
    # An absent fixture output makes accidental StaticFiles registration fail.
    attach_native_routes(
        app, {}, _Sources(), [100.0], tmp_path / "absent", production_static=True
    )
    assert tuple(app.routes[: len(original_routes)]) == original_routes
    assert len(app.routes) == len(original_routes) + 3
    with TestClient(app, base_url="https://reports.example.invalid") as client:
        assert client.get("/").content == (tmp_path / "index.html").read_bytes()
        asset = client.get("/" + PRIMARY)
        assert asset.content == (tmp_path / PRIMARY).read_bytes()
        assert asset.headers["x-content-type-options"] == "nosniff"
        assert client.head("/" + PRIMARY).headers["content-length"] == str(
            (tmp_path / PRIMARY).stat().st_size
        )


def test_native_origin_satisfies_unchanged_bff_and_oidc_configuration() -> None:
    from game_market_intel.api.bff_auth_runtime import BffAuthenticationHttpConfig
    from game_market_intel.authentication.auth0_profile import (
        Auth0ProviderProfileConfiguration,
    )
    from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
    from game_market_intel.authentication.oidc_initiation import (
        OidcInitiationProviderConfiguration,
    )

    config = BffAuthenticationHttpConfig(
        "auth0",
        ORIGIN,
        OidcInitiationProviderConfiguration(
            ORIGIN,
            "report-http-client",
            ORIGIN + "/api/v1/auth/callback",
            ("openid", "email"),
        ),
        Auth0ProviderProfileConfiguration(
            "report-http-client",
            "report-connection",
            "Synthetic-Database",
            "https://claims.example.invalid/claims/auth0-session-attestation",
        ),
    )
    config.require_enabled()
    OidcEndpointOriginPolicy(frozenset({ORIGIN}))
