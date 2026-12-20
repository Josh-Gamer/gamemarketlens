"""Real image-client process loss, not whole BFF worker restart acceptance.

Only the current labelled synthetic loopback database is accepted. Child input
travels over private pipes, never command arguments or files. No provider IO.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from sqlalchemy import make_url, text

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    load_visual_configuration,
)
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.private_visual_admission import (
    PrivateVisualAdmission,
)
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)

BACKEND = Path(__file__).resolve().parents[2]
SCOPE = "synthetic-artwork-process-v1"
TABLE = "saved_report_visual_admissions"


def validated_url(raw):
    value = make_url(raw)
    suffix = (value.database or "").removeprefix("gmi_g16w_")
    assert len(suffix) == 12 and all(char in "0123456789abcdef" for char in suffix)
    assert value.database == "gmi_g16w_" + suffix
    assert value.drivername == "postgresql+psycopg" and value.host == "127.0.0.1"
    assert value.port is not None and 1 <= value.port <= 65535
    assert value.username == "gmi_g16k_authenticated_" + suffix
    assert value.password and len(value.password) == 43
    assert dict(value.query) == {"connect_timeout": "5", "sslmode": "disable"}
    return value


def decoded(raw):
    assert len(raw) <= 8192
    value = json.loads(raw)
    assert set(value) == {"scope", "url", "proof", "trial", "document"}
    assert value["scope"] == SCOPE
    url = validated_url(value["url"])
    proof = value["proof"]
    assert set(proof) == {
        "owner",
        "session",
        "credential",
        "deadline",
        "policy",
        "idle",
    }
    authorization = BusinessSessionAuthorization(
        UUID(proof["owner"]),
        UUID(proof["session"]),
        bytes.fromhex(proof["credential"]),
        datetime.fromisoformat(proof["deadline"]),
        proof["policy"],
        datetime.fromisoformat(proof["idle"]),
    )
    configuration = load_visual_configuration(
        {VISUAL_KEY: json.dumps(value["document"])}
    )
    assert configuration is not None and configuration.durable
    assert authorization.owner == configuration.owner_user_id
    trial = UUID(value["trial"])
    assert trial.int != 0
    return url, authorization, trial, configuration


def child(mode):
    # Identify the actual interpreter before accepting any database input. Windows
    # venv launchers have a different PID from this Python process.
    print(
        json.dumps(
            dict(
                pid=os.getpid(),
                parent=os.getppid(),
                executable=sys.executable,
                prefix=sys.prefix,
            )
        ),
        flush=True,
    )
    raw = sys.stdin.buffer.readline(8193)
    if mode == "probe":
        assert raw == b"offline-process-ownership-probe\n"
        print(json.dumps(dict(pid=os.getpid(), state="blocked")), flush=True)
        sys.stdin.buffer.read(1)
        raise AssertionError("Probe child was not terminated by its parent.")
    url, proof, trial, config = decoded(raw)
    engine = create_postgresql_engine(url)
    try:
        assert admit_application_database(engine, "authenticated") == (
            "gml-security-v42-durable-artwork"
        )
        sessions = AuthenticatedPostgresqlSessionFactory(
            create_postgresql_session_factory(engine)
        )
        admission = PrivateVisualAdmission(
            lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
                sessions, owner_user_id=owner
            ),
            trial,
        )
        identity = (
            config.owner_user_id,
            config.report_id,
            config.canonical_sha256,
            config.game_id,
        )
        with authorization_scope(proof):
            if mode == "claim":
                assert admission.artwork_status(*identity, "web").state == "not_started"
                claim = uuid4()
                assert admission.check(config, "web", claim, consume=True)
                web = admission.artwork_status(*identity, "web").model_dump()
                assert web == dict(state="preparing", can_prepare=False)
                print(
                    json.dumps(dict(pid=os.getpid(), claim=str(claim), web=web)),
                    flush=True,
                )
                # Parent kills this exact child after independent committed readback.
                sys.stdin.buffer.read(1)
                raise AssertionError("Claim child was not terminated by its parent.")
            web = admission.artwork_status(*identity, "web").model_dump()
            pdf = admission.artwork_status(*identity, "pdf").model_dump()
            assert web == dict(state="unknown", can_prepare=False)
            assert pdf == dict(state="not_started", can_prepare=True)
            assert not admission.check(config, "web", uuid4(), consume=True)
            print(json.dumps(dict(pid=os.getpid(), web=web, pdf=pdf)), flush=True)
    finally:
        engine.dispose()


class OwnedChild:
    """Own the actual interpreter, including the Windows venv redirector case."""

    def __init__(self, launcher, hello):
        assert set(hello) == {"pid", "parent", "executable", "prefix"}
        assert Path(hello["executable"]).resolve() == Path(sys.executable).resolve()
        assert Path(hello["prefix"]).resolve() == Path(sys.prefix).resolve()
        assert type(hello["pid"]) is int and hello["pid"] > 0
        assert hello["pid"] == launcher.pid or (
            os.name == "nt" and hello["parent"] == launcher.pid
        )
        self.launcher = launcher
        self.pid = hello["pid"]
        self.handle = None
        self.kernel = None
        self.exitcode = None
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            signatures = {
                "OpenProcess": (
                    [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD],
                    wintypes.HANDLE,
                ),
                "GetProcessId": ([wintypes.HANDLE], wintypes.DWORD),
                "TerminateProcess": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
                "WaitForSingleObject": (
                    [wintypes.HANDLE, wintypes.DWORD],
                    wintypes.DWORD,
                ),
                "GetExitCodeProcess": (
                    [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)],
                    wintypes.BOOL,
                ),
                "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
            }
            for name, (arguments, result) in signatures.items():
                function = getattr(kernel, name)
                function.argtypes = arguments
                function.restype = result
            handle = kernel.OpenProcess(0x100000 | 0x1000 | 1, False, self.pid)
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            self.kernel, self.handle = kernel, handle
            assert kernel.GetProcessId(handle) == self.pid

    def kill(self):
        if self.exitcode is not None:
            return
        if self.handle is not None:
            if self.kernel.WaitForSingleObject(self.handle, 0) == 258:
                assert self.kernel.TerminateProcess(self.handle, 73)
            assert self.kernel.WaitForSingleObject(self.handle, 5000) == 0
        elif self.launcher.poll() is None:
            self.launcher.kill()

    def wait(self, timeout):
        launcher_exit = self.launcher.wait(timeout=timeout)
        if self.handle is None:
            return launcher_exit
        import ctypes
        from ctypes import wintypes

        assert self.kernel.WaitForSingleObject(self.handle, int(timeout * 1000)) == 0
        actual_exit = wintypes.DWORD()
        assert self.kernel.GetExitCodeProcess(self.handle, ctypes.byref(actual_exit))
        assert actual_exit.value != 259
        return actual_exit.value


def message(stream, abort):
    received = queue.Queue()
    reader = threading.Thread(
        target=lambda: received.put(stream.readline(4097)), daemon=True
    )
    reader.start()
    try:
        raw = received.get(timeout=30)
        assert 0 < len(raw) <= 4096
        return json.loads(raw)
    except BaseException:
        if reader.is_alive():
            abort()
        raise
    finally:
        # Delivery may precede reader exit. A valid message keeps the pipe usable.
        reader.join(timeout=3)
        assert not reader.is_alive()


def launched(payload, mode):
    launcher = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-m", __name__, "--child", mode],
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    process = None
    try:
        assert launcher.stdin is not None and launcher.stdout is not None
        hello = message(launcher.stdout, launcher.stdin.close)
        process = OwnedChild(launcher, hello)
        # No database input reaches the child until its actual process is owned.
        launcher.stdin.write(payload + b"\n")
        launcher.stdin.flush()
    except BaseException:
        if process is not None:
            stopped(process)
        else:
            launcher.stdin.close()
            launcher.wait(timeout=5)
        raise
    return process


def receipt(process):
    value = message(process.launcher.stdout, process.kill)
    assert value["pid"] == process.pid
    return value


def stopped(process):
    if process.exitcode is not None:
        return process.exitcode
    process.kill()
    _, error = process.launcher.communicate(timeout=5)
    assert len(error) <= 8192
    process.diagnostic = json.loads(error) if error else None
    process.exitcode = process.wait(timeout=5)
    if process.handle is not None:
        assert process.kernel.CloseHandle(process.handle)
        process.handle = None
    return process.exitcode


def refresh_synthetic_safety(resources, proof, output):
    """Normal mocked freshness check; never renew session or image permission."""
    from game_market_intel.authentication.password_revalidation_scope import (
        protected_session,
    )
    from tools.verification.issuer_cutover_pg import NEW, gateway_for

    admin, runtime, _url, _roles, _receiver, checker, _owners = resources
    assert checker.url.host == runtime.authenticated_engine.url.host == "127.0.0.1"
    assert checker.url.database == admin.url.database
    assert checker.url.username == "gmi_r6_checker_" + admin.url.database[9:]
    with admin.connect() as c:
        prior, reset = c.execute(
            text(
                "SELECT to_jsonb(r),o.reset_value FROM gmi.external_identities i "
                "JOIN gmi.password_revalidation_observations o "
                "USING(external_identity_id) JOIN gmi.password_revalidation_requests r "
                "ON r.request_id=o.request_id "
                "WHERE i.user_id=:owner"
            ),
            dict(owner=proof.owner),
        ).one()
        session = c.scalar(
            text(
                "SELECT to_jsonb(s) FROM gmi.application_sessions s "
                "WHERE session_id=:id"
            ),
            dict(id=proof.session),
        )
    microseconds = reset * 1000000
    assert microseconds == int(microseconds)
    seconds, fraction = divmod(int(microseconds), 1000000)
    reset_text = (
        (datetime.fromtimestamp(seconds, UTC) + timedelta(microseconds=fraction))
        .isoformat()
        .replace("+00:00", "Z")
    )
    factory = httpx.MockTransport

    def transport(respond):
        def unchanged_reset(request):
            response = respond(request)
            if request.method == "GET":
                value = response.json()
                assert "last_password_reset" in value
                value["last_password_reset"] = reset_text
                return httpx.Response(200, json=value)
            return response

        return factory(unchanged_reset)

    with patch(
        "tools.verification.issuer_cutover_pg.httpx.MockTransport",
        side_effect=transport,
    ):
        gateway = gateway_for(resources, NEW, absent_first=False)
    try:
        with protected_session(proof.owner, proof.session, proof.credential_digest):
            gateway.ensure(proof.owner)
    finally:
        gateway.close()
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT to_jsonb(r) FROM gmi.password_revalidation_requests r "
                    "WHERE request_id=:id"
                ),
                dict(id=prior["request_id"]),
            )
            == prior
        )
        assert (
            c.scalar(
                text(
                    "SELECT to_jsonb(s) FROM gmi.application_sessions s "
                    "WHERE session_id=:id"
                ),
                dict(id=proof.session),
            )
            == session
        )
    (output / "synthetic-safety-preparation.json").write_text(
        json.dumps(
            dict(
                normal_mock_revalidation=True,
                prior_request_preserved=True,
                session_unchanged=True,
                password_reset_value_unchanged=True,
                real_provider_calls=0,
            )
        )
        + "\n",
        encoding="utf-8",
    )


def verify(resources, proof, config, trial, output):
    """Lose one committed Web claim after valid synthetic safety preparation."""
    admin, runtime, *_ = resources
    assert admin.url.database.startswith("gmi_g16w_")
    assert admin.url.username.startswith("gmi_g16w_admin_")
    url = runtime.authenticated_engine.url.render_as_string(hide_password=False)
    validated_url(url)
    assert proof.idle_deadline is not None
    payload = json.dumps(
        dict(
            scope=SCOPE,
            url=url,
            trial=str(trial),
            document=config.document(),
            proof=dict(
                owner=str(proof.owner),
                session=str(proof.session),
                credential=proof.credential_digest.hex(),
                deadline=proof.deadline.isoformat(),
                policy=proof.policy_version,
                idle=proof.idle_deadline.isoformat(),
            ),
        )
    ).encode("utf-8")
    decoded(payload)
    refresh_synthetic_safety(resources, proof, output)
    before = snapshot_data(admin)
    first = launched(payload, "claim")
    try:
        first_receipt = receipt(first)
        with admin.connect() as connection:
            observed = connection.execute(
                text(
                    "SELECT claims->'web'->>'claim',web_outcome "
                    "FROM gmi.saved_report_visual_admissions WHERE admission_id=:id"
                ),
                dict(id=config.admission_id),
            ).one()
        assert observed[0] == first_receipt["claim"] == observed[1]["claim"]
        assert observed[1]["state"] == "preparing"
    finally:
        first_exit = stopped(first)
        if first.diagnostic is not None:
            (output / "process-child-failure.json").write_text(
                json.dumps(first.diagnostic, indent=2) + "\n", encoding="utf-8"
            )
    assert first_exit != 0
    with admin.connect() as connection:
        remaining = connection.scalar(
            text(
                "SELECT greatest(0,extract(epoch FROM "
                "(web_outcome->>'deadline')::timestamptz-clock_timestamp())) "
                "FROM gmi.saved_report_visual_admissions WHERE admission_id=:id"
            ),
            dict(id=config.admission_id),
        )
    assert 0 <= remaining <= 24
    time.sleep(float(remaining) + 0.05)
    second = launched(payload, "inspect")
    try:
        second_receipt = receipt(second)
        assert second.wait(timeout=5) == 0
    finally:
        second_exit = stopped(second)
    assert first_receipt["pid"] != second_receipt["pid"]
    after = snapshot_data(admin)
    assert {key: rows for key, rows in after.items() if key != TABLE} == {
        key: rows for key, rows in before.items() if key != TABLE
    }
    prior = {row["admission_id"]: row for row in before[TABLE]}
    current = {row["admission_id"]: row for row in after[TABLE]}
    assert prior.keys() == current.keys()
    admission_id = str(config.admission_id)
    for identity, row in prior.items():
        if identity == admission_id:
            updated = current[identity]
            assert row["claims"] == {} and row["web_outcome"] is None
            assert set(updated["claims"]) == {"web"}
            assert updated["web_outcome"] == observed[1]
            assert updated["claims"]["web"]["claim"] == first_receipt["claim"]
            assert updated == row | {
                "claims": updated["claims"],
                "web_outcome": updated["web_outcome"],
            }
        else:
            assert current[identity] == row
    result = dict(
        scope="actual image-client process loss; not whole BFF worker restart",
        first=first_receipt,
        first_launcher_pid=first.launcher.pid,
        second=second_receipt,
        second_launcher_pid=second.launcher.pid,
        killed_exit=first_exit,
        fresh_exit=second_exit,
        original_claim_and_deadline_preserved=True,
        all_other_rows_including_reports_counts_fees_unchanged=True,
        real_provider_calls=0,
    )
    (output / "process-loss-readback.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return "actual image-client kill/restart preserves consumed Web and unused PDF"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child", choices=("claim", "inspect", "probe"), required=True)
    args = parser.parse_args()
    try:
        assert_canonical_offline_child_environment(os.environ, BACKEND)
        with installed_offline_cli_guards():
            attest_offline_cli_guards()
            child(args.child)
    except Exception as error:
        # Input includes synthetic credentials; failure text must never echo it.
        frames = [
            dict(file=Path(frame.filename).name, function=frame.name, line=frame.lineno)
            for frame in traceback.extract_tb(error.__traceback__)[-8:]
        ]
        print(
            json.dumps(dict(error=type(error).__name__, frames=frames)),
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
