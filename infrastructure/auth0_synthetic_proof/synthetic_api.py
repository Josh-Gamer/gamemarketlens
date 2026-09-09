"""Task-owned HTTPS fixture with a fixed six-receipt state machine."""

from __future__ import annotations

import datetime
import ipaddress
import os
import socket
import ssl
import threading
import time
import urllib.parse
from pathlib import Path
from typing import BinaryIO

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from contract import (
    Failure,
    Invalid,
    Record,
    encode,
    mapping,
    require,
    strict_json,
)
from isolation import Journal
from isolation import write_private as owned_write


def write_private(path: Path, value: bytes) -> None:
    owned_write(path, value, producer="server")


CLIENT_PATH = "/api/v2/clients/gmi-synthetic-client"
CREATE: Record = {
    "name": "gmi-synthetic-client",
    "app_type": "regular_web",
    "is_first_party": True,
    "oidc_conformant": True,
    "grant_types": ["authorization_code"],
    "jwt_configuration": {"alg": "RS256"},
    "token_endpoint_auth_method": "client_secret_post",
}
ROUTES = (
    ("POST", "/api/v2/clients", False),
    ("GET", CLIENT_PATH, False),
    ("GET", CLIENT_PATH, True),
    ("PATCH", CLIENT_PATH, False),
    ("PATCH", CLIENT_PATH, False),
    ("GET", CLIENT_PATH, False),
)


def certificates(root: Path) -> str:
    now = datetime.datetime.now(datetime.UTC)
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "GMI synthetic task CA")]
    )

    def authority(key: rsa.RSAPrivateKey) -> x509.Certificate:
        return (
            x509.CertificateBuilder()
            .subject_name(ca_name)
            .issuer_name(ca_name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .sign(key, hashes.SHA256())
        )

    ca = authority(ca_key)
    other = authority(other_key)
    leaf = (
        x509.CertificateBuilder()
        .subject_name(
            x509.Name(
                [x509.NameAttribute(NameOID.COMMON_NAME, "GMI synthetic loopback")]
            )
        )
        .issuer_name(ca_name)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    for name, certificate in (
        ("ca.pem", ca),
        ("untrusted-ca.pem", other),
        ("server.pem", leaf),
    ):
        write_private(root / name, certificate.public_bytes(serialization.Encoding.PEM))
    for name, key in (
        ("ca-key.pem", ca_key),
        ("server-key.pem", leaf_key),
        ("untrusted-ca-key.pem", other_key),
    ):
        write_private(
            root / name,
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ),
        )
    return leaf.fingerprint(hashes.SHA256()).hex()


class SyntheticAPI:
    lifecycle = False
    http_limit = 16
    tls_limit = 24

    def expected_receipts(self) -> int:
        return 6

    def accepted_connection(self) -> None:
        """Legacy connections are bounded by the fixed acceptance counter."""

    def __init__(
        self,
        inputs: Path,
        journal: Journal,
        canaries: dict[str, str],
        allow_effects: bool,
        failure_fd: int,
    ) -> None:
        self.inputs = inputs
        self.journal = journal
        self.canaries = canaries
        self.allow_effects = allow_effects
        self.failure_fd = failure_fd
        self.stopped = threading.Event()
        self.ready = threading.Event()
        self.lock = threading.RLock()
        self.threads: list[threading.Thread] = []
        self.connections: set[socket.socket] = set()
        self.faults: list[str] = []
        self.counts = {
            name: 0
            for name in (
                "received",
                "admitted",
                "completed",
                "effects",
                "reconciliations",
                "tls_connections",
                "tls_failures",
                "additional_received",
                "token_posts_received",
                "redirects_emitted",
            )
        }
        self.step = 0
        self.state: Record | None = None
        self.fingerprint = certificates(inputs)
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.set_alpn_protocols(["http/1.1"])
        self.context.load_cert_chain(
            str(inputs / "server.pem"), str(inputs / "server-key.pem")
        )
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.port = self.listener.getsockname()[1]
        self.listener.listen(16)
        self.listener.settimeout(0.2)
        self.journal.endpoint = "synthetic-endpoint"
        self.thread = threading.Thread(
            target=self._accept, name="proof-server", daemon=False
        )
        write_private(
            inputs / "endpoint.json",
            encode(
                {
                    "ip": "127.0.0.1",
                    "port": self.port,
                    "socket_inode": os.fstat(self.listener.fileno()).st_ino,
                    "owner_pid": os.getpid(),
                    "certificate_sha256": self.fingerprint,
                }
            ),
        )

    def fail(self, code: str) -> None:
        with self.lock:
            self.faults.append(code)
            self.stopped.set()
            try:
                os.write(self.failure_fd, encode({"fault": code}))
            except OSError:
                pass

    def start(self) -> None:
        self.thread.start()
        require(self.ready.wait(3), "server_not_ready")
        self.journal.ready()

    def command_ready(self, command: str) -> None:
        require(self.thread.is_alive() and not self.faults, "server_readiness_lost")
        self.journal.ready(command)

    def _increment(self, name: str, maximum: int) -> int:
        with self.lock:
            self.counts[name] += 1
            require(self.counts[name] <= maximum, "server_budget_" + name)
            return self.counts[name]

    def _accept(self) -> None:
        self.ready.set()
        try:
            while not self.stopped.is_set():
                try:
                    connection, address = self.listener.accept()
                except TimeoutError:
                    continue
                except OSError:
                    if self.stopped.is_set():
                        break
                    raise
                require(address[0] == "127.0.0.1", "peer_not_loopback")
                with self.lock:
                    self.counts["tls_connections"] += 1
                    number = self.counts["tls_connections"]
                connection_ref = "connection-" + str(number)
                self.journal.event("connection_accepted", connection=connection_ref)
                require(number <= self.tls_limit, "tls_connection_budget")
                self.accepted_connection()
                with self.lock:
                    self.connections.add(connection)
                    require(len(self.connections) <= 16, "service_connection_limit")
                    require(
                        sum(thread.is_alive() for thread in self.threads) < 16,
                        "service_thread_limit",
                    )
                thread = threading.Thread(
                    target=self._connection,
                    args=(connection, connection_ref),
                    name="proof-tls",
                    daemon=False,
                )
                self.threads.append(thread)
                thread.start()
        except (OSError, Invalid):
            self.fail("server_accept_failure")

    def _connection(self, raw: socket.socket, ref: str) -> None:
        connection: socket.socket = raw
        try:
            raw.settimeout(3)
            self.journal.event("tls_start", "start", connection=ref)
            try:
                secured = self.context.wrap_socket(raw, server_side=True)
            except ssl.SSLError as exc:
                self.counts["tls_failures"] += 1
                known_rejection = exc.reason in (
                    "TLSV1_ALERT_UNKNOWN_CA",
                    "SSLV3_ALERT_BAD_CERTIFICATE",
                )
                self.journal.event(
                    "tls_end",
                    "failure",
                    connection=ref,
                    code="certificate_rejection"
                    if known_rejection
                    else "unknown_failure",
                )
                require(
                    self.counts["tls_failures"] <= (12 if self.lifecycle else 8),
                    "tls_failure_budget",
                )
                require(
                    known_rejection and not self.lifecycle, "unexpected_tls_failure"
                )
                return
            connection = secured
            with self.lock:
                self.connections.discard(raw)
                self.connections.add(connection)
            self.journal.event("tls_end", connection=ref)
            with secured.makefile("rb") as reader:
                while not self.stopped.is_set():
                    secured.settimeout(3)
                    try:
                        first = reader.read(1)
                    except TimeoutError:
                        break
                    if not first:
                        break
                    with self.lock:
                        self.counts["received"] += 1
                        number = self.counts["received"]
                    request_ref = "request-" + str(number)
                    self.journal.event(
                        "ingress_start",
                        "start",
                        connection=ref,
                        request=request_ref,
                        byte_count=1,
                    )
                    if number > self.expected_receipts():
                        self.counts["additional_received"] += 1
                        self.journal.event(
                            "ingress_rejected",
                            "failure",
                            code="rejected",
                            connection=ref,
                            request=request_ref,
                        )
                        require(
                            self.counts["additional_received"]
                            <= (12 if self.lifecycle else 3),
                            "additional_received_budget",
                        )
                        raise Failure("extra_provider_receipt")
                    require(number <= self.http_limit, "http_received_budget")
                    # Excess partial arrivals have already been recorded above.
                    header_deadline = time.monotonic() + 3
                    line = first + self.read_line(reader, secured, header_deadline)
                    headers = bytearray(line)
                    require(line.endswith(b"\r\n"), "http_request_line")
                    parsed = line.decode("ascii").strip().split(" ")
                    require(
                        len(parsed) == 3 and parsed[2] == "HTTP/1.1", "http_version"
                    )
                    fields: dict[str, str] = {}
                    while True:
                        part = self.read_line(reader, secured, header_deadline)
                        headers.extend(part)
                        require(
                            len(headers) <= 16384 and part.endswith(b"\r\n"),
                            "http_headers_limit",
                        )
                        if part == b"\r\n":
                            break
                        key, separator, value = part.decode("ascii").partition(":")
                        key = key.lower()
                        require(
                            bool(separator) and key not in fields,
                            "http_header_duplicate",
                        )
                        fields[key] = value.strip()
                    require(
                        set(fields).issubset(
                            {
                                "host",
                                "authorization",
                                "content-type",
                                "content-length",
                                "user-agent",
                                "auth0-client",
                                "accept-encoding",
                                "accept",
                                "connection",
                            }
                        ),
                        "http_header_authority",
                    )
                    require(
                        fields.get("host") == f"127.0.0.1:{self.port}"
                        and fields.get("authorization")
                        == "Bearer "
                        + self.canaries["T" if isinstance(self, B2API) else "token"],
                        "http_authority",
                    )
                    size_string = fields.get("content-length", "0")
                    require(
                        size_string.isdecimal() and int(size_string) <= 65536,
                        "http_body_limit",
                    )
                    size = int(size_string)
                    if size:
                        require(
                            fields.get("content-type") == "application/json",
                            "http_media",
                        )
                    body = self.read_body(reader, secured, size)
                    require(len(body) == size, "http_body_partial")
                    write_private(
                        self.inputs / ("request-" + str(number) + ".http"),
                        bytes(headers) + body,
                    )
                    status_code, response = self.handle(
                        parsed[0], parsed[1], body, ref, request_ref
                    )
                    response_bytes = encode(response)
                    wire = (
                        f"HTTP/1.1 {status_code} OK\r\nContent-Type: application/json\r\n"
                        f"Content-Length: {len(response_bytes)}\r\n\r\n"
                    ).encode()
                    if self.lifecycle:
                        response_path = self.inputs / (
                            "response-" + str(number) + ".http"
                        )
                        write_private(response_path, wire + response_bytes)
                        if isinstance(self, (C5API, B2API)):
                            self.retain_observation(response_path, request_ref)
                    secured.settimeout(5)
                    secured.sendall(wire + response_bytes)
                    self._increment("completed", self.http_limit)
                    self.journal.event(
                        "request_completed",
                        connection=ref,
                        request=request_ref,
                        byte_count=len(response_bytes),
                    )
        except (OSError, UnicodeError, ValueError, Invalid, Failure):
            self.fail("server_request_failure")
        finally:
            connection.close()
            with self.lock:
                self.connections.discard(raw)
                self.connections.discard(connection)
            try:
                self.journal.event("connection_closed", connection=ref)
            except (OSError, Invalid):
                self.fail("server_journal_failure")

    @staticmethod
    def read_line(
        reader: BinaryIO, connection: socket.socket, deadline: float
    ) -> bytes:
        data = bytearray()
        while not data.endswith(b"\n"):
            remaining = deadline - time.monotonic()
            require(remaining > 0 and len(data) < 16384, "header_deadline_or_limit")
            connection.settimeout(remaining)
            part = reader.read(1)
            require(bool(part), "header_truncated")
            data.extend(part)
        return bytes(data)

    @staticmethod
    def read_body(reader: BinaryIO, connection: socket.socket, size: int) -> bytes:
        deadline = time.monotonic() + 5
        data = bytearray()
        while len(data) < size:
            remaining = deadline - time.monotonic()
            require(remaining > 0, "body_deadline")
            connection.settimeout(remaining)
            part = reader.read(1)
            require(bool(part), "body_truncated")
            data.extend(part)
        return bytes(data)

    def handle(
        self, method: str, target: str, body: bytes, connection: str, request: str
    ) -> tuple[int, Record]:
        with self.lock:
            if self.step >= 6:
                self.counts["additional_received"] += 1
                self.journal.event(
                    "ingress_rejected",
                    "failure",
                    code="rejected",
                    connection=connection,
                    request=request,
                )
                require(
                    self.counts["additional_received"] <= 3,
                    "additional_received_budget",
                )
                raise Failure("extra_provider_receipt")
            url = urllib.parse.urlsplit(target)
            query = urllib.parse.parse_qsl(
                url.query, keep_blank_values=True, strict_parsing=True
            )
            selected = query == [
                ("fields", "client_id"),
                ("include_fields", "true"),
            ] or (query == [("include_fields", "true"), ("fields", "client_id")])
            require(
                not url.scheme
                and not url.netloc
                and not url.fragment
                and (not query or selected),
                "http_route_query",
            )
            require(
                (method, url.path, selected) == ROUTES[self.step], "provider_sequence"
            )
            value = mapping(strict_json(body)) if body else {}
            expected: Record = (
                CREATE
                if self.step == 0
                else (
                    {"token_endpoint_auth_method": "client_secret_basic"}
                    if self.step == 3
                    else (
                        {"client_secret": self.canaries["login_v1"]}
                        if self.step == 4
                        else {}
                    )
                )
            )
            require(value == expected, "provider_request_shape")
            self._increment("admitted", 16)
            self.journal.event(
                "request_admitted",
                connection=connection,
                request=request,
                byte_count=len(body),
            )
            if self.step in (0, 3, 4):
                require(
                    self.allow_effects and self.counts["effects"] < 3, "effect_scope"
                )
                if self.step == 0:
                    self.state = dict(CREATE)
                    self.state.update(
                        {
                            "client_id": "gmi-synthetic-client",
                            "client_secret": self.canaries["initial_secret"],
                            "signing_keys": [],
                        }
                    )
                else:
                    require(self.state is not None, "missing_client")
                    assert self.state is not None
                    self.state.update(expected)
                number = self._increment("effects", 3)
                write_private(self.inputs / f"effect-{number}.json", encode(self.state))
                self.journal.event(
                    "effect_committed",
                    connection=connection,
                    request=request,
                    effect="effect-" + str(number),
                    byte_count=len(body),
                )
            self.step += 1
            require(self.state is not None, "client_not_created")
            assert self.state is not None
            return (
                201 if self.step == 1 else 200,
                {"client_id": "gmi-synthetic-client"} if selected else dict(self.state),
            )

    def stop(self) -> None:
        """Terminate the listener and join every owned service thread."""
        self.stopped.set()
        self.listener.close()
        with self.lock:
            for connection in list(self.connections):
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        self.thread.join(5)
        require(not self.thread.is_alive(), "server_accept_join")
        self.journal.event("thread_joined")
        for thread in self.threads:
            thread.join(5)
            require(not thread.is_alive(), "server_connection_join")
            self.journal.event("thread_joined")
        require(not self.connections, "server_unclosed_connections")
        self.journal.seal()


class LifecycleAPI(SyntheticAPI):
    """One held endpoint and one client across all fixed LC command windows."""

    lifecycle = True
    http_limit = 31
    tls_limit = 38

    def __init__(
        self, inputs: Path, journal: Journal, canaries: dict[str, str], failure_fd: int
    ) -> None:
        from contract import B2_CASES, B2U_CASES, C5_CASES

        require(
            (journal.case_id == "LC" and journal.suite.lifecycle)
            or (journal.case_id in C5_CASES and journal.suite.c5)
            or (journal.suite.b2 and journal.case_id in ("C5C", *B2_CASES))
            or (journal.suite.b2u and journal.case_id in ("C5C", *B2U_CASES)),
            "lifecycle_service_profile",
        )
        self.window: tuple[str, ...] = ()
        self.window_step = 0
        self.window_open = False
        self.next_command = 0
        self.window_before: dict[str, int] = {}
        super().__init__(inputs, journal, canaries, True, failure_fd)
        self.window_before = dict(self.counts)

    def expected_receipts(self) -> int:
        with self.lock:
            return self.window_before["received"] + (
                len(self.window) if self.window_open else 0
            )

    def accepted_connection(self) -> None:
        with self.lock:
            require(
                self.window_open and bool(self.window), "tls_outside_command_window"
            )

    def open_window(self, checkpoint: str) -> None:
        from contract import (
            B2_COMMANDS,
            B2_WINDOWS,
            B2U_COMMANDS,
            B2U_WINDOWS,
            C5_COMMANDS,
            C5_WINDOWS,
            LIFECYCLE_COMMANDS,
            LIFECYCLE_WINDOWS,
            B2Command,
            C5Command,
            LifecycleCommand,
        )

        commands: tuple[B2Command | C5Command | LifecycleCommand, ...] = (
            tuple(row for row in B2U_COMMANDS if row.case_id == self.journal.case_id)
            if isinstance(self, B2API) and self.journal.suite.b2u
            else tuple(
                row for row in B2_COMMANDS if row.case_id == self.journal.case_id
            )
            if isinstance(self, B2API)
            else tuple(
                row for row in C5_COMMANDS if row.case_id == self.journal.case_id
            )
            if isinstance(self, C5API)
            else LIFECYCLE_COMMANDS
        )
        windows = (
            B2U_WINDOWS
            if isinstance(self, B2API) and self.journal.suite.b2u
            else B2_WINDOWS
            if isinstance(self, B2API)
            else C5_WINDOWS
            if isinstance(self, C5API)
            else LIFECYCLE_WINDOWS
        )
        with self.lock:
            require(
                not self.window_open
                and not self.connections
                and not any(thread.is_alive() for thread in self.threads),
                "service_previous_window_live",
            )
            require(
                self.next_command < len(commands),
                "service_commands_exhausted",
            )
            row = commands[self.next_command]
            require(row.checkpoint == checkpoint, "service_command_order")
            self.window = windows.get(checkpoint, ())
            self.window_step = 0
            self.window_before = dict(self.counts)
            self.window_open = True
            self.next_command += 1
            self.journal.ready(row.command, checkpoint)

    def drain_window(self, *, complete: bool = True) -> Record:
        """Close admission after command exit; retain a source-owned prefix."""
        require(complete or isinstance(self, (C5API, B2API)), "service_prefix_profile")
        with self.lock:
            require(self.window_open, "service_window_not_open")
            self.window_open = False
            threads = list(self.threads)
            for connection in list(self.connections):
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        deadline = time.monotonic() + 5
        for thread in threads:
            thread.join(max(0, deadline - time.monotonic()))
            require(not thread.is_alive(), "checkpoint_request_thread_join")
            self.journal.event("thread_joined")
        with self.lock:
            require(
                not self.connections and not self.faults and self.thread.is_alive(),
                "checkpoint_service_not_quiescent",
            )
            self.threads = []
            delta: Record = {
                name: total - self.window_before[name]
                for name, total in self.counts.items()
            }
            observed_window = self.window[: self.window_step]
            mutation_steps = (
                ("CREATE", "NULLABLE", "TYPED")
                if isinstance(self, B2API) and self.journal.suite.b2u
                else ("CREATE", "METHOD", "SECRET1", "SECRET2")
            )
            expected_effects = sum(step in mutation_steps for step in observed_window)
            require(
                0 <= self.window_step <= len(self.window)
                and (not complete or self.window_step == len(self.window))
                and all(
                    delta[key] == self.window_step
                    for key in ("received", "admitted", "completed")
                ),
                "lifecycle_window_requests",
            )
            require(
                delta["effects"] == expected_effects
                and all(
                    delta[key] == 0
                    for key in (
                        "tls_failures",
                        "additional_received",
                        "reconciliations",
                        "token_posts_received",
                        "redirects_emitted",
                    )
                ),
                "lifecycle_window_effects",
            )
            return delta

    def binding(self) -> Record:
        from contract import sha256, validate_service_binding

        with self.lock:
            revision = self.counts["effects"]
            return validate_service_binding(
                {
                    "exists": self.state is not None,
                    "revision": revision,
                    "method": None
                    if self.state is None
                    else self.state["token_endpoint_auth_method"],
                    "secret_channel": "absent"
                    if revision == 0
                    else "G"
                    if revision < 3
                    else "V1"
                    if revision == 3
                    else "V2",
                    "state_sha256": None
                    if self.state is None
                    else sha256(encode(self.state)),
                    "effect_refs": [
                        "effect-" + str(number) for number in range(1, revision + 1)
                    ],
                }
            )

    def handle(
        self, method: str, target: str, body: bytes, connection: str, request: str
    ) -> tuple[int, Record]:
        with self.lock:
            require(
                self.window_open and self.window_step < len(self.window),
                "lifecycle_closed_http_window",
            )
            step = self.window[self.window_step]
            url = urllib.parse.urlsplit(target)
            require(
                not url.scheme
                and not url.netloc
                and not url.fragment
                and url.query
                in (
                    "",
                    "fields=client_id&include_fields=true",
                    "include_fields=true&fields=client_id",
                ),
                "lifecycle_route_query",
            )
            selected = bool(url.query)
            expected_method = (
                "POST"
                if step == "CREATE"
                else "GET"
                if step in ("FULL", "SELECT")
                else "PATCH"
            )
            require(
                method == expected_method
                and url.path == ("/api/v2/clients" if step == "CREATE" else CLIENT_PATH)
                and selected == (step == "SELECT"),
                "lifecycle_route_order",
            )
            expected: Record = (
                dict(CREATE)
                if step == "CREATE"
                else (
                    {"token_endpoint_auth_method": "client_secret_basic"}
                    if step == "METHOD"
                    else {"client_secret": self.canaries["login_v1"]}
                    if step == "SECRET1"
                    else {"client_secret": self.canaries["login_v2"]}
                    if step == "SECRET2"
                    else {}
                )
            )
            value = mapping(strict_json(body)) if body else {}
            require(
                encode(value) == encode(expected) and (method != "GET" or not body),
                "lifecycle_typed_request_shape",
            )
            self._increment("admitted", self.http_limit)
            self.journal.event(
                "request_admitted",
                connection=connection,
                request=request,
                byte_count=len(body),
            )
            if step in ("CREATE", "METHOD", "SECRET1", "SECRET2"):
                required_revision = {
                    "CREATE": 0,
                    "METHOD": 1,
                    "SECRET1": 2,
                    "SECRET2": 3,
                }[step]
                require(
                    self.allow_effects and self.counts["effects"] == required_revision,
                    "lifecycle_effect_transition",
                )
                if step == "CREATE":
                    require(self.state is None, "lifecycle_second_client")
                    self.state = {
                        **CREATE,
                        "client_id": "gmi-synthetic-client",
                        "client_secret": self.canaries["initial_secret"],
                    }
                else:
                    require(self.state is not None, "lifecycle_missing_client")
                    assert self.state is not None
                    self.state.update(expected)
                number = self._increment("effects", 4)
                write_private(self.inputs / f"effect-{number}.json", encode(self.state))
                self.journal.event(
                    "effect_committed",
                    connection=connection,
                    request=request,
                    effect="effect-" + str(number),
                    byte_count=len(body),
                )
            require(self.state is not None, "lifecycle_read_absent_client")
            assert self.state is not None
            self.window_step += 1
            self.step += 1
            status_code = 201 if step == "CREATE" else 200
            response: Record = (
                {"client_id": "gmi-synthetic-client"} if selected else dict(self.state)
            )
            return status_code, response


class C5API(LifecycleAPI):
    """Four fixed response policies over the same durable service transitions."""

    http_limit = 23
    tls_limit = 30

    def __init__(
        self, inputs: Path, journal: Journal, canaries: dict[str, str], failure_fd: int
    ) -> None:
        from contract import C5_CASES

        require(
            (journal.suite.c5 and journal.case_id in C5_CASES)
            or (journal.suite.key_material and journal.case_id == "C5C"),
            "c5_service_profile",
        )
        self.response_observations: list[Record] = []
        super().__init__(inputs, journal, canaries, failure_fd)

    def handle(
        self, method: str, target: str, body: bytes, connection: str, request: str
    ) -> tuple[int, Record]:
        from contract import C5_VARIANTS

        with self.lock:
            # The inherited owner persists the real effect before returning a copy.
            status_code, response = super().handle(
                method, target, body, connection, request
            )
            selected = self.window[self.window_step - 1] == "SELECT"
            require(self.state is not None, "c5_service_absent")
            assert self.state is not None
            before = encode(self.state)
            if not selected:
                variant = C5_VARIANTS[self.journal.case_id]
                if variant == "missing":
                    del response["client_secret"]
                elif variant == "null":
                    response["client_secret"] = None
                elif variant == "empty":
                    response["client_secret"] = ""
            require(encode(self.state) == before, "c5_projection_mutated_service")
            return status_code, response

    def retain_observation(self, response_path: Path, request_ref: str) -> None:
        from artifact_scan import c5_response_observation
        from contract import string

        with self.lock:
            observation = c5_response_observation(
                string(self.journal.checkpoint),
                self.window_step,
                request_ref,
                response_path.read_bytes(),
                self.canaries,
            )
            require(
                not any(
                    item["checkpoint_id"] == observation["checkpoint_id"]
                    and item["ordinal"] == observation["ordinal"]
                    for item in self.response_observations
                ),
                "c5_response_duplicate",
            )
            # Keep the original C5 observation shape for the compatibility child.
            self.response_observations.append(observation)


def b2_pem(marker: str) -> str:
    """A declared ASCII canary envelope, never a generated cryptographic key."""
    from contract import require

    require(
        marker.isascii() and "\n" not in marker and "\r" not in marker, "b2_pem_marker"
    )
    return "-----BEGIN PRIVATE KEY-----\n" + marker + "\n-----END PRIVATE KEY-----\n"


def b2_configuration(
    case: str, ca_certificate: str, canaries: dict[str, str]
) -> Record | None:
    from contract import B2_CASES, choice

    choice(case, B2_CASES)
    if case in ("B2M", "B2S"):
        return None
    if case == "B2P":
        return {}
    return {"cert": ca_certificate if case == "B2C" else b2_pem(canaries["HE"])}


def b2_create_request(configuration: Record | None) -> Record:
    """The exact twelve-key raw CREATE expansion, plus its optional map."""
    from contract import B2_EMPTY_LISTS

    value: Record = {
        **CREATE,
        "jwt_configuration": {"alg": "RS256", "scopes": {}},
        **{name: [] for name in B2_EMPTY_LISTS[:5]},
    }
    if configuration is not None:
        value["encryption_key"] = dict(configuration)
    return value


def b2_response(
    case: str, stage: str, certificate: str, canaries: dict[str, str]
) -> Record:
    """Project the fixed seventeen-key base without mutating stored CREATE."""
    from contract import B2_CASES, B2_RESPONSE_FORMS, B2_STAGES, choice

    choice(case, B2_CASES)
    choice(stage, B2_STAGES[case])
    value: Record = {
        **b2_create_request(None),
        "client_id": "gmi-synthetic-client",
        "client_secret": canaries["G"],
        "client_metadata": {},
        "async_approval_notification_channels": [],
        "organization_discovery_methods": [],
    }
    signing, encryption = B2_RESPONSE_FORMS[case][B2_STAGES[case].index(stage)]
    if signing != "missing":
        value["signing_keys"] = (
            None
            if signing == "null"
            else []
            if signing == "empty"
            else [{"cert": certificate, "private_key": b2_pem(canaries["HS"])}]
            if signing == "hazard"
            else [{"cert": certificate}]
        )
    if encryption != "missing":
        value["encryption_key"] = (
            None
            if encryption == "null"
            else {}
            if encryption == "empty"
            else {"cert": b2_pem(canaries["ER"])}
            if encryption == "response_secret"
            else {"cert": certificate}
        )
    return value


def b2u_configuration(
    case: str, ca_certificate: str, canaries: dict[str, str]
) -> Record:
    from contract import B2U_CASES, b2u_channel_roles, choice

    choice(case, B2U_CASES)
    require(set(canaries) == set(b2u_channel_roles(case)), "b2u_configuration_channels")
    return {"cert": ca_certificate if case == "B2UP" else b2_pem(canaries["HE"])}


def b2u_typed_request() -> Record:
    """The independently frozen eleven-key update expansion."""
    from contract import B2_EMPTY_LISTS

    return {
        **{
            key: value
            for key, value in CREATE.items()
            if key != "token_endpoint_auth_method"
        },
        **{name: [] for name in B2_EMPTY_LISTS[:5]},
    }


def b2u_response(revision: int, certificate: str, canaries: dict[str, str]) -> Record:
    from contract import integer

    require(integer(revision, 1) in (1, 2, 3), "b2u_response_committed_revision")
    return {
        **b2_create_request(None),
        "client_id": "gmi-synthetic-client",
        "client_secret": canaries["G"],
        "client_metadata": {},
        "async_approval_notification_channels": [],
        "organization_discovery_methods": [],
        "signing_keys": [{"cert": certificate}],
        "encryption_key": {"cert": certificate} if revision == 1 else None,
    }


class B2API(LifecycleAPI):
    """One durable client with source-selected key-material command windows."""

    http_limit = 13
    tls_limit = 10

    def __init__(
        self, inputs: Path, journal: Journal, canaries: dict[str, str], failure_fd: int
    ) -> None:
        from contract import (
            B2_CASES,
            B2U_CASES,
            b2_channel_roles,
            b2u_channel_roles,
            sha256,
        )

        require(
            (journal.suite.b2 and journal.case_id in B2_CASES)
            or (journal.suite.b2u and journal.case_id in B2U_CASES),
            "b2_service_profile",
        )
        roles = b2u_channel_roles if journal.suite.b2u else b2_channel_roles
        require(set(canaries) == set(roles(journal.case_id)), "b2_service_channels")
        self.response_observations: list[Record] = []
        self._b2u_publication_failed = False
        self.http_limit = (
            18 if journal.suite.b2u else 13 if journal.case_id in ("B2P", "B2H") else 10
        )
        self.tls_limit = (
            14 if journal.suite.b2u else 10 if journal.case_id in ("B2P", "B2H") else 8
        )
        super().__init__(inputs, journal, canaries, failure_fd)
        self.certificate = (inputs / "server.pem").read_text("ascii")
        self.ca_certificate = (inputs / "ca.pem").read_text("ascii")
        require(
            sha256(self.certificate.encode()) != sha256(self.ca_certificate.encode()),
            "b2_public_material_distinct",
        )
        for public in (self.certificate, self.ca_certificate):
            x509.load_pem_x509_certificate(public.encode("ascii"))
            require(
                all(marker not in public for marker in canaries.values()),
                "b2_public_material_canary",
            )
        configuration = b2u_configuration if journal.suite.b2u else b2_configuration
        self.configuration = configuration(
            journal.case_id, self.ca_certificate, canaries
        )

    def binding(self) -> Record:
        from contract import sha256, validate_b2_service, validate_b2u_service

        with self.lock:
            if self.journal.suite.b2u:
                return validate_b2u_service(
                    {
                        "exists": self.state is not None,
                        "revision": self.counts["effects"],
                        "method": None if self.state is None else "client_secret_post",
                        "secret_channel": None if self.state is None else "G",
                        "state_sha256": None
                        if self.state is None
                        else sha256(encode(self.state)),
                        "effect_refs": [
                            "effect-" + str(index)
                            for index in range(1, self.counts["effects"] + 1)
                        ],
                    }
                )
            return validate_b2_service(
                {
                    "exists": self.state is not None,
                    "revision": self.counts["effects"],
                    "method": None if self.state is None else "client_secret_post",
                    "secret_channel": None if self.state is None else "G",
                    "state_sha256": None
                    if self.state is None
                    else sha256(encode(self.state)),
                    "effect_refs": [] if self.state is None else ["effect-1"],
                }
            )

    def _b2u_original(self, name: str) -> bytes:
        import stat

        from contract import choice

        choice(
            name,
            (
                "b2u-configuration-0.json",
                "b2u-configuration-1.json",
                "effect-1.json",
                "effect-2.json",
                "effect-3.json",
            ),
        )
        path = self.inputs / name
        info = path.lstat()
        require(
            stat.S_ISREG(info.st_mode)
            and not path.is_symlink()
            and info.st_nlink == 1
            and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_size <= 65536,
            "b2u_service_original_identity",
        )
        raw = path.read_bytes()
        require(len(raw) == info.st_size, "b2u_service_original_changed")
        return raw

    def _b2u_previous_effect(self) -> tuple[str | None, str | None]:
        """Read every predecessor from its immutable original before a new call."""
        from contract import sha256, validate_b2u_effect

        previous_effect: str | None = None
        previous_state: str | None = None
        for revision in range(1, self.counts["effects"] + 1):
            raw = self._b2u_original("effect-" + str(revision) + ".json")
            receipt = validate_b2u_effect(strict_json(raw))
            require(
                raw == encode(receipt)
                and receipt["case_id"] == self.journal.case_id
                and receipt["revision"] == revision
                and receipt["previous_effect_sha256"] == previous_effect
                and receipt["before_sha256"] == previous_state,
                "b2u_effect_original_chain",
            )
            previous_effect = sha256(raw)
            previous_state = sha256(encode(receipt["after"]))
        require(
            (self.state is None and self.counts["effects"] == 0)
            or (
                self.state is not None and previous_state == sha256(encode(self.state))
            ),
            "b2u_effect_live_binding",
        )
        return previous_effect, previous_state

    def _handle_configured_removal(
        self, method: str, target: str, body: bytes, connection: str, request: str
    ) -> tuple[int, Record]:
        from contract import (
            B2U_REQUEST_ROWS,
            B2U_SUITE_CONTRACT,
            B2U_WINDOWS,
            b2u_command,
            b2u_epoch,
            sha256,
            validate_b2u_effect,
        )

        with self.lock:
            require(
                self.journal.suite is B2U_SUITE_CONTRACT
                and not self._b2u_publication_failed
                and self.window_open
                and self.window_step < len(self.window),
                "b2u_closed_http_window",
            )
            row = b2u_command(self.journal.checkpoint)
            require(
                row.case_id == self.journal.case_id
                and self.window == B2U_WINDOWS.get(row.checkpoint)
                and self.step < 8,
                "b2u_source_window",
            )
            selected = next(
                item
                for item in B2U_REQUEST_ROWS
                if item[0] == row.case_id and item[1] == self.step + 1
            )
            _, number, checkpoint, ordinal, operation, revision, _ = selected
            step = self.window[self.window_step]
            require(
                checkpoint == row.checkpoint
                and ordinal == self.window_step + 1
                and request == "request-" + str(number)
                and self.counts["effects"]
                == (revision - 1 if step != "FULL" else revision),
                "b2u_request_revision_order",
            )
            expected_method = (
                "POST" if step == "CREATE" else "GET" if step == "FULL" else "PATCH"
            )
            require(
                method == expected_method
                and target == ("/api/v2/clients" if step == "CREATE" else CLIENT_PATH),
                "b2u_exact_route",
            )
            expected = (
                b2_create_request(self.configuration)
                if step == "CREATE"
                else {"encryption_key": None}
                if step == "NULLABLE"
                else b2u_typed_request()
                if step == "TYPED"
                else {}
            )
            value = mapping(strict_json(body)) if body else {}
            require(
                encode(value) == encode(expected)
                and (not body if step == "FULL" else body.endswith(b"\n")),
                "b2u_exact_request_body",
            )
            require(
                self._b2u_original("b2u-configuration-0.json")
                == encode(self.configuration),
                "b2u_original_configuration",
            )
            if b2u_epoch(row.checkpoint) == 0:
                require(
                    not (self.inputs / "b2u-configuration-1.json").exists(),
                    "b2u_premature_generation",
                )
            else:
                require(
                    self._b2u_original("b2u-configuration-1.json") == b"null\n",
                    "b2u_removal_generation",
                )
            previous_effect, previous_state = self._b2u_previous_effect()
            receipt: Record | None = None
            if step != "FULL":
                require(
                    self.allow_effects and self.counts["effects"] < 3,
                    "b2u_effect_capacity",
                )
                if step == "CREATE":
                    require(self.state is None, "b2u_create_present_client")
                    after: Record = {
                        **value,
                        "client_id": "gmi-synthetic-client",
                        "client_secret": self.canaries["G"],
                    }
                else:
                    require(self.state is not None, "b2u_update_absent_client")
                    after = mapping(strict_json(encode(self.state)))
                    for key, field in value.items():
                        after[key] = (
                            {**mapping(after[key]), **mapping(field)}
                            if key == "jwt_configuration"
                            else field
                        )
                receipt = validate_b2u_effect(
                    {
                        "schema": "b2u_effect_v1",
                        "case_id": row.case_id,
                        "stage_id": row.stage,
                        "command_id": row.checkpoint,
                        "request_index": number,
                        "request_ordinal": ordinal,
                        "revision": revision,
                        "operation": operation,
                        "before_sha256": previous_state,
                        "after_sha256": sha256(encode(after)),
                        "after": after,
                        "previous_effect_sha256": previous_effect,
                        "semantic_change": revision != 3,
                    }
                )
            self._increment("admitted", self.http_limit)
            self.journal.event(
                "request_admitted",
                connection=connection,
                request=request,
                byte_count=len(body),
            )
            if receipt is not None:
                # Keep this latch set on any publication or event failure.
                self._b2u_publication_failed = True
                effect_name = "effect-" + str(revision)
                raw = encode(receipt)
                write_private(self.inputs / (effect_name + ".json"), raw)
                directory = os.open(
                    self.inputs,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                )
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
                require(
                    self._b2u_original(effect_name + ".json") == raw,
                    "b2u_effect_publication_readback",
                )
                self.state = mapping(receipt["after"])
                self._increment("effects", 3)
                self.journal.event(
                    "effect_committed",
                    connection=connection,
                    request=request,
                    effect=effect_name,
                    byte_count=len(body),
                )
                self._b2u_publication_failed = False
            require(
                self.state is not None and self.counts["effects"] == revision,
                "b2u_response_service_revision",
            )
            self._b2u_previous_effect()
            response = b2u_response(revision, self.certificate, self.canaries)
            self.window_step += 1
            self.step += 1
            return (201 if step == "CREATE" else 200), response

    def handle(
        self, method: str, target: str, body: bytes, connection: str, request: str
    ) -> tuple[int, Record]:
        from contract import b2_command

        # The new profile owns its three-receipt transition; old B2 stays closed.
        if self.journal.suite.b2u:
            return self._handle_configured_removal(
                method, target, body, connection, request
            )
        with self.lock:
            require(
                self.window_open and self.window_step < len(self.window),
                "b2_closed_http_window",
            )
            row = b2_command(self.journal.checkpoint)
            step = self.window[self.window_step]
            create = step == "CREATE"
            require(
                step in ("CREATE", "FULL")
                and method == ("POST" if create else "GET")
                and target == ("/api/v2/clients" if create else CLIENT_PATH),
                "b2_exact_route",
            )
            expected = b2_create_request(self.configuration) if create else {}
            value = mapping(strict_json(body)) if body else {}
            require(
                encode(value) == encode(expected) and (create or not body),
                "b2_typed_create_request",
            )
            self._increment("admitted", self.http_limit)
            self.journal.event(
                "request_admitted",
                connection=connection,
                request=request,
                byte_count=len(body),
            )
            if create:
                require(
                    self.allow_effects
                    and self.state is None
                    and self.counts["effects"] == 0
                    and row.stage == "B",
                    "b2_single_create_effect",
                )
                self.state = {
                    **value,
                    "client_id": "gmi-synthetic-client",
                    "client_secret": self.canaries["G"],
                }
                self._increment("effects", 1)
                write_private(self.inputs / "effect-1.json", encode(self.state))
                self.journal.event(
                    "effect_committed",
                    connection=connection,
                    request=request,
                    effect="effect-1",
                    byte_count=len(body),
                )
            require(
                self.state is not None and self.counts["effects"] == 1,
                "b2_read_absent_client",
            )
            before = encode(self.state)
            require(
                (self.inputs / "effect-1.json").read_bytes() == before,
                "b2_durable_effect_identity",
            )
            response = b2_response(
                self.journal.case_id, row.stage, self.certificate, self.canaries
            )
            require(encode(self.state) == before, "b2_projection_mutated_service")
            self.window_step += 1
            self.step += 1
            return (201 if create else 200), response

    def retain_observation(self, response_path: Path, request_ref: str) -> None:
        from artifact_scan import b2_response_observation, b2u_response_observation
        from contract import string

        with self.lock:
            if self.journal.suite.b2u:
                observation = b2u_response_observation(
                    string(self.journal.checkpoint),
                    self.window_step,
                    self.inputs / (request_ref + ".http"),
                    response_path,
                    self.inputs / ("effect-" + str(self.counts["effects"]) + ".json"),
                    self.certificate,
                    mapping(self.configuration),
                    self.canaries,
                )
            else:
                observation = b2_response_observation(
                    string(self.journal.checkpoint),
                    self.window_step,
                    self.inputs / (request_ref + ".http"),
                    response_path,
                    self.inputs / "effect-1.json",
                    self.certificate,
                    self.configuration,
                    self.canaries,
                )
            require(
                not any(
                    item["command_id"] == observation["command_id"]
                    and item["request_ordinal"] == observation["request_ordinal"]
                    for item in self.response_observations
                ),
                "b2_response_duplicate",
            )
            self.response_observations.append(observation)
