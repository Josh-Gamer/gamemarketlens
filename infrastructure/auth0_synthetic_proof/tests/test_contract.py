"""Complete contract, admission, event and fixed API unit tests using doubles."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock


def _load_sources() -> None:
    root = Path(__file__).resolve().parents[1]
    for name in ("contract", "isolation", "artifact_scan", "synthetic_api", "worker"):
        if name in sys.modules:
            continue
        path = root / (name + ".py")
        if path.is_symlink() or path.stat().st_uid != os.getuid():
            raise RuntimeError("unit_source_ownership")
        specification = importlib.util.spec_from_file_location(name, path)
        if specification is None or specification.loader is None:
            raise RuntimeError("fixed_source_loader")
        module = importlib.util.module_from_spec(specification)
        sys.modules[name] = module
        specification.loader.exec_module(module)


_load_sources()


class ContractTests(unittest.TestCase):
    def test_json_rejects_duplicates_nonfinite_and_wrong_types(self) -> None:
        import contract as c

        for raw in (
            '{"a":1,"a":2}',
            "NaN",
            "Infinity",
            "-Infinity",
            '{"x":1e999}',
            '{"a":',
        ):
            with self.subTest(raw=raw), self.assertRaises(c.Invalid):
                c.strict_json(raw)
        for value in (True, False, 1.0, "1", None, -1):
            with self.subTest(value=value), self.assertRaises(c.Invalid):
                c.integer(value)
        self.assertEqual(c.integer(0), 0)

    def test_closed_keys_paths_and_hashes(self) -> None:
        import contract as c

        invalid_values: list[c.JSON] = [{"a": 1, "extra": 0}, {}, []]
        for value in invalid_values:
            with self.subTest(value=value), self.assertRaises(c.Invalid):
                c.mapping(value, ("a",))
        for path_value in ("../x", "/x", "x//y", "./x", "a/../b", "C:/x", "a\\b", ""):
            with self.subTest(value=path_value), self.assertRaises(c.Invalid):
                c.relative_path(path_value)
        for hash_value in ("0" * 63, "G" * 64, "a" * 65):
            with self.subTest(value=hash_value), self.assertRaises(c.Invalid):
                c.digest(hash_value)

    def test_cli_rejects_old_suite_duplicate_unknown_and_existing_root(self) -> None:
        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bundle = root / "bundle"
            bundle.mkdir()
            normal = [
                "--suite",
                c.SUITE,
                "--bundle-root",
                str(bundle),
                "--evidence-root",
                str(root / "new"),
            ]
            self.assertEqual(
                c.parse_cli(normal), (c.LEGACY_CONTRACT, bundle, root / "new")
            )
            candidates = [
                normal + ["--resume"],
                ["--suite", "fresh-basic", *normal[2:]],
                ["--suite", c.SUITE, "--suite", c.SUITE, *normal[4:]],
                [*normal[:4], "--evidence-root", str(bundle)],
                [*normal[:2], "--bundle-root", "relative", *normal[4:]],
            ]
            for arguments in candidates:
                with self.subTest(arguments=arguments), self.assertRaises(c.Invalid):
                    c.parse_cli(arguments)

    def test_environment_checks_presence_without_values(self) -> None:
        import contract as c

        for key in (
            "AUTH0_DOMAIN",
            "AWS_PROFILE",
            "https_proxy",
            "TF_LOG",
            "TF_CLI_ARGS_apply",
            "TF_REATTACH_PROVIDERS",
            "TF_VAR_login_secret",
            "SSL_CERT_FILE",
            "LD_PRELOAD",
            "SSH_AUTH_SOCK",
        ):
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(c.Invalid, "^forbidden_environment_present$"),
            ):
                c.check_environment({key: ""})
        c.check_environment({"PATH": "/qualified", "HOME": "/owned"})

    def test_client_unknown_is_not_server_zero(self) -> None:
        import contract as c

        values = c.counters(True)
        self.assertIsNone(values["attempted"])
        self.assertIsNone(values["retries"])
        self.assertIsNone(values["redirects"])
        c.validate_counts(values, True)
        values["attempted"] = 6
        with self.assertRaises(c.Invalid):
            c.validate_counts(values, True)
        values = c.counters(True)
        values["received"] = None
        with self.assertRaises(c.Invalid):
            c.validate_counts(values, True)
        self.assertEqual(
            len(c.uncertainties(True)), len(c.CLIENT_COUNTERS) + len(c.CLIENT_STAGES)
        )

    def test_only_frozen_engine_commands(self) -> None:
        import contract as c

        self.assertEqual(len(c.COMMANDS), 10)
        self.assertEqual(sum(args[0] == "apply" for args in c.COMMANDS), 1)
        self.assertFalse(
            {"destroy", "import", "state"} & {args[0] for args in c.COMMANDS}
        )
        self.assertIn("-lockfile=readonly", c.COMMANDS[2])
        self.assertIn("-refresh=false", c.COMMANDS[5])
        self.assertEqual(c.BUDGETS["effects_aggregate"], 3)
        self.assertEqual(c.BUDGETS["api_aggregate"], 64)

    def test_bundle_guard_does_not_trust_self_asserted_manifest(self) -> None:
        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "bundle.json").write_bytes(c.encode({"schema": c.BUNDLE_SCHEMA}))
            with self.assertRaisesRegex(c.Invalid, "unqualified_bundle_identity"):
                c.validate_bundle(root)

    def test_symlink_ancestor_and_source_scope_rejected(self) -> None:
        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "link").symlink_to(root, target_is_directory=True)
            with self.assertRaises(c.Invalid):
                c.private_ancestors(root / "link/new")
            source = root / "infrastructure/auth0_synthetic_proof"
            source.mkdir(parents=True)
            with self.assertRaisesRegex(c.Invalid, "source_scope"):
                c.source_inventory(source)

    def test_exit_and_signal_never_conflated(self) -> None:
        import contract as c

        c.validate_exit(
            {"command_id": "apply", "exit": 1, "signal": None, "not_started": False}
        )
        c.validate_exit(
            {"command_id": "child", "exit": None, "signal": 9, "not_started": False}
        )
        for value in (
            {"command_id": "apply", "exit": 0, "signal": 9, "not_started": False},
            {"command_id": "apply", "exit": None, "signal": None, "not_started": False},
            {"command_id": "apply", "exit": True, "signal": None, "not_started": False},
        ):
            with self.assertRaises(c.Invalid):
                c.validate_exit(cast(c.JSON, value))


class BudgetRegressionTests(unittest.TestCase):
    def fixture(self, root: Path) -> Path:
        import contract as c
        from isolation import write_private

        path = root / "native-budget.json"
        write_private(path, c.encode(c.empty_correction_budget()))
        write_private(path.with_name("native-budget.lock"), b"")
        return path

    def test_effect_original_survives_failed_outer_delivery(self) -> None:
        from unittest.mock import patch

        import contract as c
        from isolation import Journal
        from synthetic_api import CREATE, SyntheticAPI

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = self.fixture(root)
            ledger = c.BudgetLedger(path)
            ledger.reserve("unit-run", root / "run", {})
            api = cast(SyntheticAPI, APITests().fixture(root))
            journal = Journal(
                root / "events.jsonl", "unit-run", "Q1", "server", "family", None, None
            )
            journal.endpoint = "endpoint"
            journal.ready("apply")
            journal.delivery_fd = 991
            api.journal = journal

            def deliver(_fd: int, raw: bytes) -> int:
                event = c.mapping(c.strict_json(raw))
                if event["kind"] == "effect_committed":
                    raise OSError("synthetic delivery failure")
                ledger.observe(event)
                return len(raw)

            with (
                patch("isolation.os.write", side_effect=deliver),
                self.assertRaises(OSError),
            ):
                api.handle(
                    "POST", "/api/v2/clients", c.encode(CREATE), "conn", "request"
                )
            self.assertTrue((root / "effect-1.json").is_file())
            self.assertEqual(api.counts["effects"], 1)
            self.assertEqual(ledger.counts["effects"], 0)
            self.assertIn(b"effect_committed", (root / "events.jsonl").read_bytes())
            journal.output.close()
            ledger.close()
            with self.assertRaisesRegex(c.Invalid, "budget_incomplete_run"):
                c.BudgetLedger(path)

    def test_parent_exit_or_kill_keeps_reservation_for_new_process(self) -> None:
        import subprocess

        import contract as c

        helper = (
            "import importlib.util, pathlib, sys, os, signal; "
            "s=importlib.util.spec_from_file_location('contract',sys.argv[1]); "
            "m=importlib.util.module_from_spec(s); sys.modules['contract']=m; "
            "s.loader.exec_module(m); "
            "b=m.BudgetLedger(pathlib.Path(sys.argv[2])); "
            "b.reserve('unit-run',pathlib.Path(sys.argv[2]).parent/'run',{}); "
            "os.kill(os.getpid(),signal.SIGKILL) if sys.argv[3]=='kill' else os._exit(7)"
        )
        for ending in ("exit", "kill"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path = self.fixture(root)
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        helper,
                        str(Path(__file__).resolve().parents[1] / "contract.py"),
                        str(path),
                        ending,
                    ],
                    env={},
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
                self.assertEqual(result.returncode, -9 if ending == "kill" else 7)
                with self.assertRaisesRegex(c.Invalid, "budget_incomplete_run"):
                    c.BudgetLedger(path)
                row = c.mapping(
                    c.sequence(c.mapping(c.strict_json(path.read_bytes()))["runs"])[0]
                )
                self.assertEqual(c.mapping(row["reserved"])["effects"], 3)
                self.assertFalse(row["counts_complete"])

    def test_partial_parse_loss_duplicates_and_distinct_events(self) -> None:
        import contract as c
        from isolation import Journal

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ledger = c.BudgetLedger(self.fixture(root))
            ledger.reserve("unit-run", root / "run", {})
            journal = Journal(
                root / "events.jsonl", "unit-run", "Q1", "server", "family", None, None
            )
            journal.endpoint = "endpoint"
            journal.ready("apply")
            event = journal.event("ingress_start", connection="conn", request="one")
            self.assertTrue(ledger.observe(event))
            self.assertFalse(ledger.observe(event))
            second = journal.event("ingress_start", connection="conn", request="two")
            self.assertTrue(ledger.observe(second))
            self.assertEqual(ledger.counts["received"], 2)
            changed = dict(second)
            changed["request_ref"] = "different"
            with self.assertRaisesRegex(c.Invalid, "budget_conflicting_delivery"):
                ledger.observe(changed)
            with self.assertRaises(c.Invalid):
                ledger.observe(c.strict_json(b'{"partial":'))
            ledger.quarantine()
            journal.output.close()
            ledger.close()
            with self.assertRaises(c.Invalid):
                c.BudgetLedger(root / "native-budget.json")

    def test_additional_receipt_failure_has_real_budget_event(self) -> None:
        import contract as c
        from isolation import Journal
        from synthetic_api import SyntheticAPI

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ledger = c.BudgetLedger(self.fixture(root))
            ledger.reserve("unit-run", root / "run", {})
            api = cast(SyntheticAPI, APITests().fixture(root))
            journal = Journal(
                root / "events.jsonl", "unit-run", "Q1", "server", "family", None, None
            )
            journal.endpoint = "endpoint"
            journal.ready("apply")
            api.journal = journal
            api.step = 6
            with self.assertRaises(c.Failure):
                api.handle("GET", "/unexpected", b"", "conn", "extra")
            for line in (root / "events.jsonl").read_bytes().splitlines():
                ledger.observe(c.strict_json(line))
            self.assertEqual(api.counts["additional_received"], 1)
            self.assertEqual(ledger.counts["additional_received"], 1)
            journal.output.close()
            ledger.close()

    def test_atomic_snapshot_keeps_concurrency_on_stable_lock(self) -> None:
        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = self.fixture(root)
            owner = c.BudgetLedger(path)
            before = path.stat().st_ino
            owner.reserve("unit-run", root / "run", {})
            self.assertNotEqual(before, path.stat().st_ino)
            with self.assertRaises(BlockingIOError):
                c.BudgetLedger(path)
            owner.close()

    def test_persistence_failures_and_torn_write_refuse_admission(self) -> None:
        from unittest.mock import patch

        import contract as c

        original_fdopen = os.fdopen
        for operation in ("write", "flush", "fsync", "replace"):
            # This loop injects one persistence failure into each fresh fixture.
            with (
                self.subTest(operation=operation),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder)
                path = self.fixture(root)
                ledger = c.BudgetLedger(path)

                def bad_stream(fd: int, mode: str, failure: str = operation) -> object:
                    stream = original_fdopen(fd, mode)
                    proxy = MagicMock(wraps=stream)
                    proxy.__enter__.return_value = proxy
                    proxy.__exit__.side_effect = lambda *args: stream.close()
                    getattr(proxy, failure).side_effect = OSError(
                        "synthetic persistence failure"
                    )
                    return proxy

                target = "fdopen" if operation in ("write", "flush") else operation
                effect = (
                    bad_stream
                    if target == "fdopen"
                    else OSError("synthetic persistence failure")
                )
                with (
                    patch.object(os, target, side_effect=effect),
                    self.assertRaises(OSError),
                ):
                    ledger.reserve("unit-run", root / "run", {})
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = self.fixture(root)
            path.write_bytes(b'{"torn":')
            with self.assertRaises(c.Invalid):
                c.BudgetLedger(path)

    def test_completion_requires_final_evidence_and_exact_counts(self) -> None:
        import contract as c
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = self.fixture(root)
            ledger = c.BudgetLedger(path)
            ledger.reserve("unit-run", root / "run", {})
            observed = {name: 0 for name in c.TASK_CAPACITY}
            with self.assertRaises(OSError):
                ledger.complete(cast(c.Record, observed))
            (root / "run").mkdir(mode=0o700)
            write_private(root / "run/run.json", b"{}")
            write_private(root / "run/summary.json", b"{}")
            wrong = dict(observed)
            wrong["effects"] = 1
            with self.assertRaisesRegex(c.Invalid, "budget_final_reconciliation"):
                ledger.complete(cast(c.Record, wrong))
            ledger.complete(cast(c.Record, observed))
            ledger.close()
            reopened = c.BudgetLedger(path)
            row = c.mapping(c.sequence(reopened.value["runs"])[0])
            self.assertEqual(row["status"], "verified_complete")
            self.assertTrue(row["counts_complete"])
            self.assertEqual(row["unknown_totals"], [])
            self.assertEqual(c.mapping(row["reserved"])["effects"], 0)
            with self.assertRaisesRegex(c.Invalid, "task_grant_already_used"):
                reopened.reserve("second-run", root / "another-root", {})
            reopened.close()

    def test_successful_termination_cannot_reopen_uncertain_budget(self) -> None:
        from unittest.mock import patch

        import contract as c

        source = Path(__file__).resolve().parents[1]
        specification = importlib.util.spec_from_file_location(
            "run_proof", source / "run_proof.py"
        )
        assert specification is not None and specification.loader is not None
        runner = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(runner)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ledger_path = self.fixture(root)
            namespace = MagicMock()
            namespace.start.side_effect = OSError("synthetic capture loss")
            namespace.terminate.return_value = {"reaped": True}
            with (
                patch.object(c, "check_environment"),
                patch.object(c, "validate_bundle", return_value=({}, "0" * 64)),
                patch.object(
                    c,
                    "source_inventory",
                    return_value={name: "0" * 64 for name in c.SOURCE_FILES},
                ),
                patch.object(
                    c,
                    "parse_cli",
                    side_effect=[
                        (c.LEGACY_CONTRACT, root / "bundle", root / "run"),
                        c.Invalid("guard"),
                        c.Invalid("guard"),
                    ],
                ),
                patch.object(c, "ledger_path", return_value=ledger_path),
                patch("isolation.OwnedNamespace", return_value=namespace),
            ):
                self.assertEqual(runner.main(), 2)
            namespace.terminate.assert_called_once()
            retained = c.mapping(c.strict_json(ledger_path.read_bytes()))
            self.assertTrue(retained["blocked"])

    def test_directory_sync_failure_during_admission_and_completion(self) -> None:
        from collections.abc import Callable
        from unittest.mock import patch

        import contract as c
        from isolation import write_private

        for phase in ("admission", "completion"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path = self.fixture(root)
                ledger = c.BudgetLedger(path)
                if phase == "completion":
                    ledger.reserve("unit-run", root / "run", {})
                    (root / "run").mkdir(mode=0o700)
                    write_private(root / "run/run.json", b"{}")
                    write_private(root / "run/summary.json", b"{}")
                original_sync = c.sync_directory

                def fail_budget_directory(
                    directory: Path,
                    budget_directory: Path = root,
                    sync: Callable[[Path], None] = original_sync,
                ) -> None:
                    if directory == budget_directory:
                        raise OSError("synthetic directory sync failure")
                    sync(directory)

                with (
                    patch.object(
                        c, "sync_directory", side_effect=fail_budget_directory
                    ),
                    self.assertRaises(OSError),
                ):
                    if phase == "admission":
                        ledger.reserve("unit-run", root / "run", {})
                    else:
                        ledger.complete({name: 0 for name in c.TASK_CAPACITY})
                assert ledger.current is not None
                self.assertFalse(ledger.current["counts_complete"])
                self.assertEqual(ledger.current["reserved"], c.TASK_CAPACITY)
                self.assertEqual(
                    ledger.current["conservative_consumption"], c.TASK_CAPACITY
                )
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path)

    def test_prelaunch_validation_failure_has_honest_lifetime(self) -> None:
        import contract as c
        from isolation import OwnedNamespace

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            namespace = OwnedNamespace(root, root, root, {})
            with self.assertRaises(c.Invalid):
                namespace.start()
            lifetime = namespace.terminate()
            namespace.close_pipes()
            self.assertTrue(lifetime["not_started"])
            self.assertTrue(lifetime["reap_complete"])
            self.assertIsNone(lifetime["bwrap_exit"])


class JournalTests(unittest.TestCase):
    """Producer records and delivery integrity remain independently checked."""

    def journal_bytes(self) -> bytes:
        from isolation import Journal

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.jsonl"
            journal = Journal(
                path, "unit-run", "Q0", "supervisor", "unit-family", None, None
            )
            journal.ready()
            journal.ready("probe")
            journal.event("process_start")
            journal.event("process_end")
            journal.seal()
            return path.read_bytes()

    def test_healthy_seal_and_identical_delivery_duplicate(self) -> None:
        from isolation import reconcile_journal

        raw = self.journal_bytes()
        lines = raw.splitlines(keepends=True)
        self.assertEqual(len(reconcile_journal(raw)), 6)
        self.assertEqual(len(reconcile_journal(lines[0] + raw)), 6)

    def test_missing_first_last_gap_reordering_conflicting_duplicate(self) -> None:
        import contract as c
        from isolation import reconcile_journal

        raw = self.journal_bytes()
        lines = raw.splitlines(keepends=True)
        changed = c.mapping(c.strict_json(lines[0]))
        changed["result"] = "failure"
        candidates = [
            b"".join(lines[1:]),
            b"".join(lines[:-1]),
            b"".join(lines[:2] + lines[3:]),
            lines[1] + lines[0] + b"".join(lines[2:]),
            lines[0] + c.encode(changed) + b"".join(lines[1:]),
            raw[:-1],
            b"",
        ]
        for candidate in candidates:
            with (
                self.subTest(candidate_hash=c.sha256(candidate)),
                self.assertRaises(c.Invalid),
            ):
                reconcile_journal(candidate)

    def test_loss_overflow_and_missing_required_refs(self) -> None:
        import contract as c
        from isolation import reconcile_journal

        raw = self.journal_bytes()
        lines = raw.splitlines(keepends=True)
        last = c.mapping(c.strict_json(lines[-1]))
        c.mapping(last["safe_detail"])["lost"] = 1
        with self.assertRaises(c.Invalid):
            reconcile_journal(b"".join(lines[:-1]) + c.encode(last))
        event = c.mapping(c.strict_json(lines[2]))
        event["kind"] = "request_completed"
        with self.assertRaises(c.Invalid):
            c.validate_event(event)
        event = c.mapping(c.strict_json(lines[0]))
        event["schema"] = "gmi_auth0_synthetic_observation_v1"
        with self.assertRaises(c.Invalid):
            c.validate_event(event)
        event["schema"] = c.EVENT_SCHEMA
        event["evidence_profile"] = "strict_p0"
        with self.assertRaises(c.Invalid):
            c.validate_event(event)

    def test_byte_identical_requests_have_distinct_ingress_references(self) -> None:
        import contract as c
        from isolation import Journal, reconcile_journal

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.jsonl"
            journal = Journal(path, "unit-run", "Q1", "server", "family", None, None)
            journal.endpoint = "endpoint"
            journal.ready("apply")
            for number in (1, 2):
                journal.event(
                    "ingress_start",
                    connection="shared-connection",
                    request="request-" + str(number),
                    byte_count=1,
                )
            journal.seal()
            events = reconcile_journal(path.read_bytes())
            arrivals = [event for event in events if event["kind"] == "ingress_start"]
            self.assertEqual(len(arrivals), 2)
            self.assertNotEqual(arrivals[0]["request_ref"], arrivals[1]["request_ref"])
            self.assertEqual(c.counters(True)["attempted"], None)


class APITests(unittest.TestCase):
    def fixture(self, root: Path) -> object:
        from isolation import Journal
        from synthetic_api import SyntheticAPI

        api = SyntheticAPI.__new__(SyntheticAPI)
        api.inputs = root
        api.journal = cast(Journal, MagicMock(spec=Journal))
        api.canaries = {
            "token": "synthetic-token",
            "initial_secret": "synthetic-initial",
            "login_v1": "synthetic-login",
        }
        api.allow_effects = True
        api.lock = threading.RLock()
        api.counts = {key: 0 for key in ("admitted", "effects", "additional_received")}
        api.step = 0
        api.state = None
        return api

    def test_exact_six_shapes_and_three_durable_effects(self) -> None:
        import contract as c
        from synthetic_api import CLIENT_PATH, CREATE, SyntheticAPI

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            api = cast(SyntheticAPI, self.fixture(root))
            steps: list[tuple[str, str, c.Record]] = [
                ("POST", "/api/v2/clients", CREATE),
                ("GET", CLIENT_PATH, {}),
                ("GET", CLIENT_PATH + "?include_fields=true&fields=client_id", {}),
                (
                    "PATCH",
                    CLIENT_PATH,
                    {"token_endpoint_auth_method": "client_secret_basic"},
                ),
                ("PATCH", CLIENT_PATH, {"client_secret": "synthetic-login"}),
                ("GET", CLIENT_PATH, {}),
            ]
            for number, (method, path, body) in enumerate(steps):
                code, response = api.handle(
                    method,
                    path,
                    c.encode(body) if body else b"",
                    "connection",
                    "request-" + str(number),
                )
                self.assertEqual(code, 201 if number == 0 else 200)
                if number == 2:
                    self.assertEqual(response, {"client_id": "gmi-synthetic-client"})
            self.assertEqual(api.counts["effects"], 3)
            self.assertEqual(len(list(root.glob("effect-*.json"))), 3)
            self.assertEqual(
                api.state["client_secret"] if api.state else None, "synthetic-login"
            )
            with self.assertRaises(c.Failure):
                api.handle("GET", CLIENT_PATH, b"", "connection", "request-extra")

    def test_unknown_body_route_query_and_effect_scope_rejected(self) -> None:
        import contract as c
        from synthetic_api import CREATE, SyntheticAPI

        with tempfile.TemporaryDirectory() as folder:
            for method, target, body in (
                ("POST", "/api/v2/clients", {**CREATE, "extra": True}),
                ("POST", "/oauth/token", CREATE),
                ("POST", "/api/v2/clients?fields=client_id", CREATE),
                ("POST", "https://example.invalid/api/v2/clients", CREATE),
            ):
                api = cast(SyntheticAPI, self.fixture(Path(folder)))
                with self.subTest(target=target), self.assertRaises(c.Invalid):
                    api.handle(method, target, c.encode(body), "connection", "request")
                self.assertEqual(api.counts["effects"], 0)
            api = cast(SyntheticAPI, self.fixture(Path(folder)))
            api.allow_effects = False
            with self.assertRaises(c.Invalid):
                api.handle(
                    "POST", "/api/v2/clients", c.encode(CREATE), "connection", "request"
                )
            self.assertEqual(api.counts["effects"], 0)

    def test_engine_schema_and_plan_semantics(self) -> None:
        import contract as c
        from worker import inspect_engine_document

        documents: list[c.JSON] = [
            {"resource_changes": []},
            {
                "resource_changes": [
                    {"address": "other.resource", "change": {"actions": ["create"]}},
                ]
            },
        ]
        for document in documents:
            with self.assertRaises(c.Invalid):
                inspect_engine_document("show_plan", c.encode(document))
        with self.assertRaises(c.Invalid):
            inspect_engine_document("output", b'{"leak":"synthetic"}')
        inspect_engine_document("output", b"{}")


class PluginIPCTests(unittest.TestCase):
    def test_socket_aliases_are_counted_once_and_closed(self) -> None:
        import socket

        from isolation import Journal, PluginTracer

        with tempfile.TemporaryDirectory() as folder:
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
            )
            tracer.syscall_entry(10, 41, (socket.AF_UNIX, socket.SOCK_STREAM, 0))
            tracer.syscall_exit(10, 7)
            tracer.syscall_entry(10, 32, (7,))
            tracer.syscall_exit(10, 8)
            self.assertEqual(tracer.active_sockets(), 1)
            tracer.syscall_entry(10, 3, (7,))
            tracer.syscall_exit(10, 0)
            self.assertEqual(tracer.active_sockets(), 1)
            tracer.syscall_entry(10, 3, (8,))
            tracer.syscall_exit(10, 0)
            self.assertEqual(tracer.active_sockets(), 0)

    def test_delayed_close_does_not_remove_reused_descriptor(self) -> None:
        import socket

        from isolation import Journal, PluginTracer, TraceTask

        for tracked in (False, True):
            with self.subTest(tracked=tracked), tempfile.TemporaryDirectory() as folder:
                tracer = PluginTracer(
                    10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
                )
                if tracked:
                    tracer.syscall_entry(
                        10, 41, (socket.AF_UNIX, socket.SOCK_STREAM, 0)
                    )
                    tracer.syscall_exit(10, 7)
                tracer.tasks[11] = TraceTask(tracer.tasks[10].descriptors)
                tracer.syscall_entry(10, 3, (7,))
                tracer.syscall_entry(11, 41, (socket.AF_UNIX, socket.SOCK_STREAM, 0))
                tracer.syscall_exit(11, 7)
                replacement = tracer.tasks[11].descriptors[7]
                tracer.syscall_exit(10, 0)
                self.assertIs(tracer.tasks[10].descriptors.get(7), replacement)
                self.assertEqual(tracer.active_sockets(), 1)

    def test_fifth_socket_and_ninth_connection_fail_closed(self) -> None:
        import socket

        import contract as c
        from isolation import Journal, PluginTracer

        with tempfile.TemporaryDirectory() as folder:
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
            )
            for fd in range(4):
                tracer.syscall_entry(10, 41, (socket.AF_UNIX, socket.SOCK_STREAM, 0))
                tracer.syscall_exit(10, fd)
            tracer.syscall_entry(10, 41, (socket.AF_UNIX, socket.SOCK_STREAM, 0))
            with self.assertRaises(c.Invalid):
                tracer.syscall_exit(10, 4)
            tracer = PluginTracer(
                10,
                cast(Journal, MagicMock()),
                1234,
                0,
                Path(folder) / "connections-trace.json",
            )
            tracer.connections = 9
            with self.assertRaises(c.Invalid):
                tracer.constrain()

    def test_unobserved_socket_and_nonprivate_addresses_fail(self) -> None:
        import socket
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer

        with tempfile.TemporaryDirectory() as folder:
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
            )
            with self.assertRaises(c.Invalid):
                tracer.syscall_entry(10, 42, (7, 1, 16))
            for payload in (
                b"\x01\x00\x00abstract",
                b"\x01\x00/home/private.sock\x00",
                b"\x02\x00\x01\xbb" + socket.inet_aton("203.0.113.1") + bytes(8),
            ):
                with (
                    patch.object(tracer, "memory", return_value=payload),
                    self.assertRaises(c.Invalid),
                ):
                    tracer.address(10, 1, len(payload))


class SocketClassificationTests(unittest.TestCase):
    def test_private_dns_datagrams_are_recorded_separately(self) -> None:
        import socket
        from unittest.mock import patch

        from isolation import Journal, PluginTracer

        with tempfile.TemporaryDirectory() as folder:
            journal = MagicMock()
            tracer = PluginTracer(
                10, cast(Journal, journal), 1234, 0, Path(folder) / "trace.json"
            )
            tracer.syscall_entry(10, 41, (socket.AF_INET, socket.SOCK_DGRAM, 0))
            tracer.syscall_exit(10, 7)
            with patch.object(
                tracer, "address", return_value=("plugin", "127.0.0.1:53")
            ):
                tracer.syscall_entry(10, 42, (7, 1, 16))
            tracer.syscall_exit(10, 0)
            self.assertEqual(tracer.connections, 0)
            self.assertEqual(tracer.peak, 0)
            self.assertEqual(tracer.ipc_calls[0]["kind"], "isolated_dns")
            self.assertEqual(tracer.ipc_calls[0]["result"], 0)
            journal.event.assert_not_called()

    def test_other_datagram_endpoints_fail(self) -> None:
        import socket
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer

        with tempfile.TemporaryDirectory() as folder:
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
            )
            tracer.syscall_entry(10, 41, (socket.AF_INET, socket.SOCK_DGRAM, 0))
            tracer.syscall_exit(10, 7)
            with (
                patch.object(
                    tracer, "address", return_value=("plugin", "127.0.0.1:99")
                ),
                self.assertRaises(c.Invalid),
            ):
                tracer.syscall_entry(10, 42, (7, 1, 16))


class PtraceReadTests(unittest.TestCase):
    def test_group_exit_requires_observed_cause_and_terminal_wait(self) -> None:
        from isolation import Journal, PluginTracer

        with tempfile.TemporaryDirectory() as folder:
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
            )
            task = tracer.tasks[10]
            task.state = "stopped"
            task.group = 10
            task.pending = (35, ())
            self.assertFalse(tracer.await_group_exit(10, 0x420E))
            tracer.group_exits[10] = 0
            self.assertTrue(tracer.await_group_exit(10, 0x420E))
            self.assertEqual(task.state, "exit_wait")
            self.assertIsNone(task.pending)
            self.assertTrue(
                cast(dict[str, object], tracer.exit_transitions[0])[
                    "terminal_wait_still_required"
                ]
            )

    def test_group_exit_does_not_cover_missing_socket_observation(self) -> None:
        import contract as c
        from isolation import Journal, PluginTracer

        for number in (41, 42, 43, 49, 53, 288):
            with tempfile.TemporaryDirectory() as folder:
                tracer = PluginTracer(
                    10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
                )
                tracer.tasks[10].state = "stopped"
                tracer.tasks[10].group = 10
                tracer.tasks[10].pending = (number, ())
                tracer.group_exits[10] = 0
                with self.assertRaises(c.Invalid):
                    tracer.await_group_exit(10, 0x420E)
                self.assertEqual(tracer.exit_transitions, [])

    def test_permission_error_and_unexplained_esrch_remain_invalid(self) -> None:
        import ctypes
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer

        for number in (1, 3):
            with tempfile.TemporaryDirectory() as folder:
                tracer = PluginTracer(
                    10, cast(Journal, MagicMock()), 1234, 0, Path(folder) / "trace.json"
                )
                tracer.tasks[10].state = "stopped"

                def failed(*_args: object, error_number: int = number) -> int:
                    ctypes.set_errno(error_number)
                    return -1

                with (
                    patch.object(tracer.libc, "ptrace", side_effect=failed) as call,
                    patch.object(
                        tracer,
                        "safe_process_status",
                        return_value={"State": "t (tracing stop)", "TracerPid": "999"},
                    ),
                    self.assertRaises(c.Invalid),
                ):
                    tracer.ptrace(0x420E, 10)
                self.assertEqual(call.call_count, 1)
                self.assertEqual(tracer.exit_transitions, [])


class SummaryLedgerTypeTests(unittest.TestCase):
    def fixture(self) -> dict[str, object]:
        import contract as c

        cases: list[dict[str, object]] = []
        for name in c.CASE_IDS:
            provider = name in ("Q1", "Q2")
            counts = c.counters(provider)
            if name == "Q1":
                counts.update(
                    {
                        "received": 6,
                        "admitted": 6,
                        "completed": 6,
                        "effects": 3,
                        "tls_connections": 1,
                    }
                )
            elif name == "Q2":
                counts.update({"tls_connections": 4, "tls_failures": 4})
            producers = [
                {
                    "producer": owner,
                    "epoch": "test-" + owner,
                    "coverage_ids": [
                        "producer_ready",
                        "producer_end",
                        "journal_sealed",
                    ],
                    "ready_seq": 1,
                    "final_seq": 3,
                    "produced": 3,
                    "delivered": 3,
                    "lost": 0,
                    "seal_sha256": "0" * 64,
                    "completeness": "complete",
                }
                for owner in c.PRODUCERS
            ]
            observation: dict[str, object] = {
                "client_gate": "not_claimed",
                "client_status": "not_observed_by_design"
                if provider
                else "no_provider_proven",
                "server_gate": "pass",
                "lifetime_gate": "pass",
                "coverage_ids": [
                    "producer_ready",
                    "producer_end",
                    "journal_sealed",
                ],
                "ledger_metadata": {
                    "producers": producers,
                    "outer_reconciled": True,
                    "injected_child_invalid": False,
                },
                "client_stage_counts": c.client_stages(provider),
                "source_expectations": {
                    "q1_received": 6,
                    "q1_effects": 3,
                    "label": "source_derived",
                },
            }
            cases.append(
                {
                    "id": name,
                    "validity": "valid",
                    "omission": "pass" if provider else "blocked",
                    "control_result": "not_applicable" if name == "Q1" else "pass",
                    "expected_exit": [],
                    "actual_exit": [],
                    "request_counts": counts,
                    "uncertainty": c.uncertainties(provider),
                    "artifact_completeness": "complete",
                    "safe_findings": [],
                    "observation": observation,
                }
            )
        counts = c.counters(True)
        counts.update(
            {
                "received": 6,
                "admitted": 6,
                "completed": 6,
                "effects": 3,
                "tls_connections": 5,
                "tls_failures": 4,
            }
        )
        return {
            "schema": c.SUMMARY_SCHEMA,
            "evidence_profile": c.PROFILE,
            "suite": c.SUITE,
            "source_commit": c.BASELINE,
            "versions": {
                "terraform": c.TF_VERSION,
                "provider": c.PROVIDER_VERSION,
                "python": "3.13.15",
                "cryptography": "50.0.1",
                "bubblewrap": "0.11.0",
            },
            "safe_platform": "linux_amd64",
            "cases": cases,
            "totals": {
                "request_counts": counts,
                "client_stage_counts": c.client_stages(True),
                "uncertainty": c.uncertainties(True, "aggregate"),
            },
            "artifact_metadata": [],
            "residual_gates": list(c.RESIDUAL_GATES),
        }

    def test_complete_schema_double_roundtrip(self) -> None:
        import contract as c

        value = cast(c.Record, self.fixture())
        self.assertEqual(c.validate_summary(c.strict_json(c.encode(value))), value)

    def test_ledger_integer_fields_reject_boolean_and_float(self) -> None:
        import contract as c

        for field, invalid in (
            ("ready_seq", True),
            ("ready_seq", 1.0),
            ("lost", False),
            ("lost", 0.0),
        ):
            value = cast(c.Record, self.fixture())
            case = c.mapping(c.sequence(value["cases"])[0])
            observation = c.mapping(case["observation"])
            ledger = c.mapping(
                c.sequence(c.mapping(observation["ledger_metadata"])["producers"])[0]
            )
            ledger[field] = invalid
            with self.subTest(field=field, value=invalid), self.assertRaises(c.Invalid):
                c.validate_summary(value)


class LifecycleContractTests(unittest.TestCase):
    def packet(self, case: str = "LC") -> dict[str, object]:
        import contract as c

        return {
            "suite": c.LIFECYCLE_SUITE,
            "evidence_profile": c.LIFECYCLE_PROFILE,
            "case_id": case,
            "run_id": "unit-lifecycle",
            "mode": "case",
            "source_hashes": {name: "0" * 64 for name in c.LIFECYCLE_SOURCES},
            "peer_port": None,
            "fault": None,
            "command_id": None,
            "checkpoint_id": None,
        }

    def test_two_closed_profiles_and_three_flag_dispatch(self) -> None:
        import contract as c

        self.assertEqual(set(c.SUITE_CONTRACTS), {c.SUITE, c.LIFECYCLE_SUITE})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "bundle").mkdir()
            for suite in c.SUITE_CONTRACTS.values():
                parsed = c.parse_cli(
                    [
                        "--suite",
                        suite.suite,
                        "--bundle-root",
                        str(root / "bundle"),
                        "--evidence-root",
                        str(root / "unused"),
                    ]
                )
                self.assertIs(parsed[0], suite)
                self.assertEqual(parsed[1:], (root / "bundle", root / "unused"))
            for invalid in ("LC1", "credential-lifecycle", "", True):
                with self.subTest(invalid=invalid), self.assertRaises(c.Invalid):
                    c.selected_suite(invalid)
        with self.assertRaises(TypeError):
            cast(dict[str, object], c.SUITE_CONTRACTS)["injected"] = object()

    def test_private_packet_scope_profile_identity_and_types(self) -> None:
        import contract as c

        packet = self.packet()
        self.assertIs(
            c.packet_suite(cast(c.Record, packet)), c.LIFECYCLE_SUITE_CONTRACT
        )
        for row in c.LIFECYCLE_COMMANDS:
            value = {
                **packet,
                "mode": "engine",
                "command_id": row.command,
                "checkpoint_id": row.checkpoint,
            }
            self.assertIs(
                c.packet_suite(cast(c.Record, value)), c.LIFECYCLE_SUITE_CONTRACT
            )
        defects: list[dict[str, object]] = [
            {"evidence_profile": c.PROFILE},
            {"extra": None},
            {"checkpoint_id": "LC5_apply"},
            {"mode": "peer"},
            {"fault": "stubborn"},
            {"source_hashes": {name: "0" * 64 for name in c.SOURCE_FILES}},
            {"source_hashes": {name: True for name in c.LIFECYCLE_SOURCES}},
            {"mode": "engine", "command_id": "apply", "checkpoint_id": "LC3_apply"},
            {"mode": "engine", "command_id": "apply", "checkpoint_id": "LC5_plan"},
        ]
        for defect in defects:
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.packet_suite(cast(c.Record, {**packet, **defect}))
        q0 = {**self.packet("Q0"), "peer_port": True}
        with self.assertRaises(c.Invalid):
            c.packet_suite(cast(c.Record, q0))
        legacy = {
            key: value
            for key, value in self.packet("Q1").items()
            if key not in ("suite", "evidence_profile", "checkpoint_id")
        }
        legacy["source_hashes"] = {name: "0" * 64 for name in c.SOURCE_FILES}
        self.assertIs(c.packet_suite(cast(c.Record, legacy)), c.LEGACY_CONTRACT)

    def test_all_q4_controls_preserve_fault_identity_for_fixed_helper(self) -> None:
        import contract as c

        for suite in (c.LEGACY_CONTRACT, c.LIFECYCLE_SUITE_CONTRACT):
            for fault in (
                "server_sequence",
                "capture_loss",
                "lifetime_overflow",
                "stubborn",
            ):
                packet = self.packet("Q4")
                packet.update(
                    {"mode": "engine", "command_id": "stubborn", "fault": fault}
                )
                if not suite.lifecycle:
                    for key in ("suite", "evidence_profile", "checkpoint_id"):
                        packet.pop(key)
                    packet["source_hashes"] = {
                        name: "0" * 64 for name in c.SOURCE_FILES
                    }
                with self.subTest(suite=suite.suite, fault=fault):
                    self.assertIs(c.packet_suite(cast(c.Record, packet)), suite)
                    for defect in (
                        {"command_id": "apply"},
                        {"command_id": "ipc_probe"},
                        {"fault": None},
                        {"fault": "unknown"},
                        {"mode": "case"},
                    ):
                        with self.assertRaises(c.Invalid):
                            c.packet_suite(cast(c.Record, {**packet, **defect}))

    def test_exact_34_commands_windows_and_nonduplicated_totals(self) -> None:
        import contract as c

        rows = c.LIFECYCLE_COMMANDS
        self.assertEqual(len(rows), 34)
        self.assertEqual(len(c.CHECKPOINT_IDS), 35)
        self.assertEqual(
            [sum(row.stage == stage for row in rows) for stage in c.LIFECYCLE_STAGES],
            [10, 5, 4, 5, 5, 5],
        )
        self.assertEqual(
            [row.checkpoint for row in rows if row.expected_exit == 2],
            ["LC1_plan", "LC5_plan"],
        )
        self.assertNotIn("LC3_apply", c.CHECKPOINT_IDS)
        self.assertEqual(
            c.LIFECYCLE_WINDOWS["LC1_apply"],
            ("CREATE", "FULL", "SELECT", "METHOD", "SECRET1", "FULL"),
        )
        self.assertEqual(
            c.LIFECYCLE_WINDOWS["LC5_apply"], ("SELECT", "SECRET2", "FULL")
        )
        received = sum(len(window) for window in c.LIFECYCLE_WINDOWS.values())
        effects = sum(
            step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
            for window in c.LIFECYCLE_WINDOWS.values()
            for step in window
        )
        self.assertEqual((received, effects, received + 6, effects + 3), (19, 4, 25, 7))
        for row in rows:
            self.assertEqual(
                row.arguments[0],
                {
                    "fmt": "fmt",
                    "schema": "providers",
                    "show_plan": "show",
                    "show_state": "show",
                }.get(row.command, row.command),
            )
            self.assertFalse(
                {"destroy", "import", "refresh", "-auto-approve"} & set(row.arguments)
            )
            if row.command == "apply":
                self.assertTrue(row.arguments[-1].endswith(".tfplan"))

    def test_v3_journal_prefix_and_legacy_frames_remain_distinct(self) -> None:
        import contract as c
        from isolation import Journal, reconcile_journal

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for suite in c.SUITE_CONTRACTS.values():
                path = root / (suite.profile + ".jsonl")
                journal = Journal(
                    path,
                    "unit-lifecycle",
                    "Q1",
                    "server",
                    "family",
                    None,
                    None,
                    suite=suite,
                )
                journal.ready("plan")
                prefix = journal.frozen_prefix()
                events = reconcile_journal(path.read_bytes(), suite, prefix=True)
                self.assertEqual(prefix["produced"], len(events))
                self.assertEqual(events[0]["schema"], suite.event_schema)
                wrong = (
                    c.LEGACY_CONTRACT if suite.lifecycle else c.LIFECYCLE_SUITE_CONTRACT
                )
                with self.assertRaises(c.Invalid):
                    c.validate_event(events[0], wrong)
                for changed in (
                    {**events[0], "seq": True},
                    {**events[0], "unknown": 1},
                ):
                    with self.assertRaises(c.Invalid):
                        c.validate_event(changed, suite)
                with self.assertRaises(c.Invalid):
                    reconcile_journal(path.read_bytes(), suite)
                journal.seal()
                self.assertEqual(
                    reconcile_journal(path.read_bytes(), suite)[-1]["kind"],
                    "journal_sealed",
                )
                with self.assertRaises(c.Invalid):
                    reconcile_journal(path.read_bytes(), suite, prefix=True)

    def test_exact_environment_channels_markers_and_no_ambient_inheritance(
        self,
    ) -> None:
        import contract as c
        from worker import lifecycle_environment

        canaries = {
            name: "synthetic-" + name
            for name in (
                "token",
                "initial_secret",
                "login_v1",
                "same_marker_changed",
                "login_v2",
            )
        }
        for stage, login, marker in (
            ("LC1", "login_v1", "1"),
            ("LC2", "login_v1", "1"),
            ("LC3", "same_marker_changed", "1"),
            ("LC4", "login_v1", "1"),
            ("LC5", "login_v2", "2"),
            ("LC6", "login_v2", "2"),
        ):
            environment = lifecycle_environment(stage, 12345, canaries)
            self.assertEqual(len(environment), 15)
            self.assertEqual(environment["TF_VAR_login_secret"], canaries[login])
            self.assertEqual(environment["TF_VAR_credential_version"], marker)
            self.assertEqual(
                environment["TF_VAR_provisioning_token"], canaries["token"]
            )
            self.assertEqual(environment["TF_VAR_domain"], "127.0.0.1:12345")
            self.assertNotIn("HTTPS_PROXY", environment)
        for port in (True, 0, 65536):
            with self.assertRaises(c.Invalid):
                lifecycle_environment("LC1", port, canaries)

    def ledger_fixture(self, root: Path) -> tuple[Path, Path]:
        import contract as c
        from isolation import write_private

        path = root / "native-budget.json"
        write_private(path, c.encode(c.empty_budget(c.LIFECYCLE_SUITE_CONTRACT)))
        write_private(root / "native-budget.lock", b"")
        bundle = root / "unit-bundle"
        bundle.mkdir(mode=0o700)
        write_private(bundle / "bundle.json", b'{"synthetic_unit_bundle":true}')
        return path, bundle

    def test_new_grant_durable_reservation_lock_and_no_second_admission(self) -> None:
        from unittest.mock import patch

        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.ledger_fixture(root)
            suite = c.LIFECYCLE_SUITE_CONTRACT
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, suite)
                ledger.reserve(
                    "unit-lifecycle",
                    root / "run",
                    {name: "0" * 64 for name in c.LIFECYCLE_SOURCES},
                    bundle,
                )
                with self.assertRaises(BlockingIOError):
                    c.BudgetLedger(path, suite)
                actual = c.mapping(
                    c.sequence(c.mapping(c.strict_json(path.read_bytes()))["runs"])[0]
                )
                self.assertEqual(actual["reserved"], suite.limits)
                self.assertEqual(actual["unknown_totals"], list(c.BUDGET_FIELDS))
                self.assertEqual(
                    actual["observed"], {name: 0 for name in c.BUDGET_FIELDS}
                )
                self.assertEqual(actual["conservative_consumption"], suite.limits)
                with self.assertRaises(c.Invalid):
                    ledger.reserve("second", root / "second", {}, bundle)
                ledger.close()
                with self.assertRaisesRegex(c.Invalid, "budget_incomplete_run"):
                    c.BudgetLedger(path, suite)
            with self.assertRaises(c.Invalid):
                c.BudgetLedger(path, c.LEGACY_CONTRACT)

    def test_new_grant_wrong_identity_capacity_and_unknown_keys(self) -> None:
        import contract as c

        for defect in (
            "schema",
            "grant",
            "baseline",
            "evidence_profile",
            "contract_blob",
            "unknown",
            "boolean",
        ):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path, _ = self.ledger_fixture(root)
                value = c.mapping(c.strict_json(path.read_bytes()))
                if defect == "boolean":
                    c.mapping(value["capacity"])["reconciliations"] = False
                else:
                    value[defect] = "wrong"
                path.write_bytes(c.encode(value))
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, c.LIFECYCLE_SUITE_CONTRACT)

    def test_command_snapshot_order_duplicate_event_loss_and_quarantine(self) -> None:
        from unittest.mock import patch

        import contract as c
        from isolation import Journal

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.ledger_fixture(root)
            suite = c.LIFECYCLE_SUITE_CONTRACT
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, suite)
                ledger.reserve(
                    "unit-lifecycle",
                    root / "run",
                    {name: "0" * 64 for name in c.LIFECYCLE_SOURCES},
                    bundle,
                )
                with self.assertRaises(c.Invalid):
                    ledger.admit_command("LC", "LC1_version")
                ledger.seal_checkpoint("LC0", "1" * 64, c.counters(False), "2" * 64)
                with self.assertRaises(c.Invalid):
                    ledger.admit_command("LC", "LC5_apply")
                ledger.admit_command("LC", "LC1_version")
                with self.assertRaises(c.Invalid):
                    ledger.admit_command("LC", "LC1_version")
                journal = Journal(
                    root / "events.jsonl",
                    "unit-lifecycle",
                    "LC",
                    "supervisor",
                    "family",
                    None,
                    None,
                    suite=suite,
                )
                journal.ready("version", "LC1_version")
                event = journal.event("ipc_open", connection="unit-connection")
                self.assertTrue(ledger.observe(event))
                self.assertFalse(ledger.observe(event))
                self.assertEqual(ledger.counts["plugin_connections"], 1)
                with self.assertRaisesRegex(c.Invalid, "budget_conflicting_delivery"):
                    ledger.observe({**event, "connection_ref": "different"})
                with self.assertRaises(c.Invalid):
                    ledger.observe(c.strict_json(b'{"lost":'))
                ledger.quarantine()
                journal.seal()
                retained = ledger.status_projection()
                self.assertEqual(retained["status"], "quarantined")
                self.assertEqual(retained["reserved"], suite.limits)
                self.assertEqual(retained["unknown_totals"], list(c.BUDGET_FIELDS))
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, suite)

    def test_new_grant_persistence_failure_blocks_launch_and_settlement(self) -> None:
        from unittest.mock import patch

        import contract as c

        for target in ("fsync", "replace"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path, bundle = self.ledger_fixture(root)
                with patch.object(
                    c,
                    "QUALIFIED_BUNDLE_HASH",
                    c.sha256((bundle / "bundle.json").read_bytes()),
                ):
                    ledger = c.BudgetLedger(path, c.LIFECYCLE_SUITE_CONTRACT)
                    with (
                        patch.object(
                            os,
                            target,
                            side_effect=OSError("synthetic persistence fault"),
                        ),
                        self.assertRaises(OSError),
                    ):
                        ledger.reserve(
                            "unit-lifecycle",
                            root / "run",
                            {name: "0" * 64 for name in c.LIFECYCLE_SOURCES},
                            bundle,
                        )
                    self.assertIsNotNone(ledger.current)
                    assert ledger.current is not None
                    self.assertEqual(ledger.current["status"], "in_flight")
                    self.assertFalse(ledger.current["counts_complete"])
                    ledger.close()
                    with self.assertRaises(c.Invalid):
                        c.BudgetLedger(path, c.LIFECYCLE_SUITE_CONTRACT)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.ledger_fixture(root)
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, c.LIFECYCLE_SUITE_CONTRACT)
                ledger.reserve(
                    "unit-lifecycle",
                    root / "run",
                    {name: "0" * 64 for name in c.LIFECYCLE_SOURCES},
                    bundle,
                )
                with self.assertRaises(OSError):
                    ledger.complete({name: 0 for name in c.BUDGET_FIELDS})
                ledger.quarantine()
                self.assertEqual(
                    ledger.status_projection()["reserved"],
                    c.LIFECYCLE_SUITE_CONTRACT.limits,
                )
                ledger.close()

    def test_new_grant_process_exit_and_kill_keep_full_reservation(self) -> None:
        import subprocess
        from unittest.mock import patch

        import contract as c

        helper = (
            "import importlib.util, pathlib, sys, os, signal; "
            "s=importlib.util.spec_from_file_location('contract',sys.argv[1]); "
            "m=importlib.util.module_from_spec(s); sys.modules['contract']=m; "
            "s.loader.exec_module(m); p=pathlib.Path(sys.argv[2]); "
            "bundle=p.parent/'unit-bundle'; "
            "m.QUALIFIED_BUNDLE_HASH=m.sha256((bundle/'bundle.json').read_bytes()); "
            "b=m.BudgetLedger(p,m.LIFECYCLE_SUITE_CONTRACT); "
            "b.reserve('unit-crash',p.parent/'run',"
            "{name:'0'*64 for name in m.LIFECYCLE_SOURCES},bundle); "
            "b.admit_command('Q0','Q0_probe'); "
            "os.kill(os.getpid(),signal.SIGKILL) if sys.argv[3]=='kill' else os._exit(7)"
        )
        for ending in ("exit", "kill"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path, bundle = self.ledger_fixture(root)
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-c",
                        helper,
                        str(Path(__file__).resolve().parents[1] / "contract.py"),
                        str(path),
                        ending,
                    ],
                    env={},
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
                self.assertEqual(result.returncode, -9 if ending == "kill" else 7)
                with (
                    patch.object(
                        c,
                        "QUALIFIED_BUNDLE_HASH",
                        c.sha256((bundle / "bundle.json").read_bytes()),
                    ),
                    self.assertRaisesRegex(c.Invalid, "budget_incomplete_run"),
                ):
                    c.BudgetLedger(path, c.LIFECYCLE_SUITE_CONTRACT)
                row = c.mapping(
                    c.sequence(c.mapping(c.strict_json(path.read_bytes()))["runs"])[0]
                )
                self.assertEqual(row["reserved"], c.LIFECYCLE_SUITE_CONTRACT.limits)
                self.assertEqual(row["conservative_consumption"], row["reserved"])
                self.assertEqual(row["unknown_totals"], list(c.BUDGET_FIELDS))
                self.assertFalse(row["counts_complete"])
                admissions = c.sequence(row["checkpoint_admissions"])
                self.assertEqual(len(admissions), 1)
                self.assertEqual(c.mapping(admissions[0])["status"], "admitted")


class LifecycleAPITests(unittest.TestCase):
    def fixture(self, root: Path) -> object:
        import contract as c
        from isolation import Journal
        from synthetic_api import LifecycleAPI

        # No socket, certificate, provider or native grant is created by this double.
        api = LifecycleAPI.__new__(LifecycleAPI)
        api.inputs = root
        api.journal = cast(Journal, MagicMock(spec=Journal))
        api.canaries = {
            name: "unit-" + name
            for name in (
                "token",
                "initial_secret",
                "login_v1",
                "same_marker_changed",
                "login_v2",
            )
        }
        api.allow_effects = True
        api.lock = threading.RLock()
        api.counts = {name: 0 for name in c.COUNTERS}
        api.state = None
        api.step = 0
        api.window = ()
        api.window_step = 0
        api.window_open = False
        api.next_command = 0
        api.window_before = dict(api.counts)
        api.connections = set()
        api.threads = []
        api.faults = []
        thread = MagicMock(spec=threading.Thread)
        thread.is_alive.return_value = True
        api.thread = cast(threading.Thread, thread)
        return api

    def test_one_client_34_windows_exact_19_receipts_and_four_original_effects(
        self,
    ) -> None:
        import contract as c
        from synthetic_api import CLIENT_PATH, CREATE, LifecycleAPI

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            api = cast(LifecycleAPI, self.fixture(root))
            self.assertEqual(api.binding()["secret_channel"], "absent")
            deltas = []
            for row in c.LIFECYCLE_COMMANDS:
                api.open_window(row.checkpoint)
                for step in c.LIFECYCLE_WINDOWS.get(row.checkpoint, ()):
                    method = (
                        "POST"
                        if step == "CREATE"
                        else "GET"
                        if step in ("FULL", "SELECT")
                        else "PATCH"
                    )
                    target = "/api/v2/clients" if step == "CREATE" else CLIENT_PATH
                    if step == "SELECT":
                        target += "?include_fields=true&fields=client_id"
                    body: c.Record = (
                        dict(CREATE)
                        if step == "CREATE"
                        else (
                            {"token_endpoint_auth_method": "client_secret_basic"}
                            if step == "METHOD"
                            else {"client_secret": api.canaries["login_v1"]}
                            if step == "SECRET1"
                            else {"client_secret": api.canaries["login_v2"]}
                            if step == "SECRET2"
                            else {}
                        )
                    )
                    api.counts["received"] += 1  # The HTTP reader is a unit double.
                    status, response = api.handle(
                        method,
                        target,
                        c.encode(body) if body else b"",
                        "unit-connection",
                        "unit-request",
                    )
                    api.counts["completed"] += 1  # Unit acknowledgement, not telemetry.
                    self.assertEqual(status, 201 if step == "CREATE" else 200)
                    self.assertEqual(
                        set(response),
                        {"client_id"}
                        if step == "SELECT"
                        else {*CREATE, "client_id", "client_secret"},
                    )
                delta = api.drain_window()
                deltas.append(delta)
                self.assertEqual(
                    delta["received"], len(c.LIFECYCLE_WINDOWS.get(row.checkpoint, ()))
                )
                if row.command != "apply":
                    self.assertEqual(delta["effects"], 0)
            self.assertEqual((api.counts["received"], api.counts["effects"]), (19, 4))
            self.assertEqual(sum(c.integer(value["effects"]) for value in deltas), 4)
            self.assertEqual(api.binding()["secret_channel"], "V2")
            self.assertEqual(api.binding()["revision"], 4)
            self.assertEqual(len(list(root.glob("effect-*.json"))), 4)
            for revision, channel in (
                (1, "initial_secret"),
                (2, "initial_secret"),
                (3, "login_v1"),
                (4, "login_v2"),
            ):
                state = c.mapping(
                    c.strict_json(
                        (root / ("effect-" + str(revision) + ".json")).read_bytes()
                    )
                )
                self.assertEqual(state["client_secret"], api.canaries[channel])
                self.assertEqual(
                    state["token_endpoint_auth_method"],
                    "client_secret_post" if revision == 1 else "client_secret_basic",
                )
            with self.assertRaises(c.Invalid):
                api.open_window("LC1_version")
            with self.assertRaises(c.Invalid):
                api.handle("GET", CLIENT_PATH, b"", "unit-connection", "extra")

    def test_stage_jump_zero_window_typed_body_and_no_unapproved_method(self) -> None:
        import contract as c
        from synthetic_api import CLIENT_PATH, CREATE, LifecycleAPI

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            api = cast(LifecycleAPI, self.fixture(root))
            with self.assertRaises(c.Invalid):
                api.open_window("LC5_apply")
            api.open_window("LC1_version")
            with self.assertRaises(c.Invalid):
                api.accepted_connection()
            with self.assertRaises(c.Invalid):
                api.handle("GET", CLIENT_PATH, b"", "connection", "request")
            self.assertEqual(api.counts["effects"], 0)
            for defect in (
                {**CREATE, "is_first_party": 1},
                {**CREATE, "unknown": None},
            ):
                candidate = cast(LifecycleAPI, self.fixture(root))
                candidate.window_open = True
                candidate.window = ("CREATE",)
                with self.assertRaises(c.Invalid):
                    candidate.handle(
                        "POST",
                        "/api/v2/clients",
                        c.encode(defect),
                        "connection",
                        "request",
                    )
                self.assertEqual(candidate.counts["effects"], 0)
            candidate = cast(LifecycleAPI, self.fixture(root))
            candidate.window_open = True
            candidate.window = ("SECRET2",)
            with self.assertRaises(c.Invalid):
                candidate.handle(
                    "PATCH",
                    CLIENT_PATH,
                    c.encode({"token_endpoint_auth_method": "client_secret_basic"}),
                    "connection",
                    "request",
                )
            self.assertEqual(candidate.counts["effects"], 0)


class LifecycleSchemaTests(unittest.TestCase):
    def summary(self) -> object:
        import contract as c

        value = c.mapping(cast(c.JSON, SummaryLedgerTypeTests().fixture()))
        suite = c.LIFECYCLE_SUITE_CONTRACT
        value.update(
            {
                "schema": suite.summary_schema,
                "evidence_profile": suite.profile,
                "suite": suite.suite,
                "source_commit": suite.baseline,
            }
        )
        cases = c.sequence(value["cases"])
        parent = c.mapping(c.strict_json(c.encode(cases[1])))
        stages: list[c.JSON] = []
        for stage, received, effects in (
            ("LC1", 6, 3),
            ("LC2", 2, 0),
            ("LC3", 2, 0),
            ("LC4", 2, 0),
            ("LC5", 5, 1),
            ("LC6", 2, 0),
        ):
            child = c.mapping(c.strict_json(c.encode(parent)))
            child["id"] = stage
            counts = c.counters(True)
            counts.update(
                {
                    "received": received,
                    "admitted": received,
                    "completed": received,
                    "effects": effects,
                    "tls_connections": received,
                }
            )
            child["request_counts"] = counts
            exits: list[c.JSON] = [
                {
                    "command_id": row.checkpoint,
                    "exit": row.expected_exit,
                    "signal": None,
                    "not_started": False,
                }
                for row in c.LIFECYCLE_COMMANDS
                if row.stage == stage
            ]
            child["expected_exit"] = exits
            child["actual_exit"] = c.strict_json(c.encode(exits))
            stages.append(child)
        parent["id"] = "LC"
        parent_counts = c.counters(True)
        for key in c.COUNTERS:
            if key not in c.CLIENT_COUNTERS:
                parent_counts[key] = sum(
                    c.integer(c.mapping(c.mapping(stage)["request_counts"])[key])
                    for stage in stages
                )
        parent["request_counts"] = parent_counts
        for name in ("expected_exit", "actual_exit"):
            parent[name] = [
                item for stage in stages for item in c.sequence(c.mapping(stage)[name])
            ]
        cases.append(parent)
        value["lifecycle_checkpoints"] = stages
        totals = c.mapping(value["totals"])
        counts = c.mapping(totals["request_counts"])
        for key in c.COUNTERS:
            if key not in c.CLIENT_COUNTERS:
                counts[key] = sum(
                    c.integer(c.mapping(c.mapping(case)["request_counts"])[key])
                    for case in cases
                )
        value["grant_status"] = {
            "status": "in_flight",
            "reserved": cast(c.Record, suite.limits),
            "observed": {
                key: 1 if key == "plugin_connections" else counts[key]
                for key in c.BUDGET_FIELDS
            },
            "conservative_consumption": cast(c.Record, suite.limits),
            "unknown_totals": list(c.BUDGET_FIELDS),
            "final_evidence": None,
        }
        return value

    def test_lifecycle_summary_exact_stages_no_double_count_and_ledger_binding(
        self,
    ) -> None:
        import contract as c

        value = c.mapping(cast(c.JSON, self.summary()))
        suite = c.LIFECYCLE_SUITE_CONTRACT
        self.assertIs(c.validate_summary(value, suite), value)
        self.assertEqual(
            c.mapping(c.mapping(value["totals"])["request_counts"])["received"], 25
        )
        with self.assertRaises(c.Invalid):
            c.validate_summary(value, c.LEGACY_CONTRACT)
        for defect in (
            "extra",
            "profile",
            "duplicate_stage",
            "parent_count",
            "grant_count",
            "missing_command",
            "bool_count",
            "client_claim",
        ):
            broken = c.mapping(c.strict_json(c.encode(value)))
            stages = c.sequence(broken["lifecycle_checkpoints"])
            if defect == "extra":
                broken["unknown"] = None
            elif defect == "profile":
                broken["evidence_profile"] = c.PROFILE
            elif defect == "duplicate_stage":
                stages[1] = stages[0]
            elif defect == "parent_count":
                c.mapping(c.mapping(c.sequence(broken["cases"])[-1])["request_counts"])[
                    "received"
                ] = 38
            elif defect == "grant_count":
                c.mapping(c.mapping(broken["grant_status"])["observed"])["received"] = (
                    24
                )
            elif defect == "missing_command":
                c.sequence(c.mapping(stages[2])["actual_exit"]).pop()
            elif defect == "bool_count":
                c.mapping(c.mapping(stages[0])["request_counts"])["effects"] = True
            else:
                c.mapping(c.mapping(stages[0])["observation"])["client_gate"] = "pass"
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_summary(broken, suite)

    def checkpoint(self) -> object:
        import contract as c

        absent: c.Record = {key: None for key in c.STATE_KEYS}
        absent.update({"exists": False, "format": "absent"})
        service: c.Record = {
            "exists": False,
            "revision": 0,
            "method": None,
            "secret_channel": "absent",
            "state_sha256": None,
            "effect_refs": [],
        }
        value: c.Record = {
            "schema": c.CHECKPOINT_SCHEMA,
            "run_id": "unit-checkpoint",
            "evidence_profile": c.LIFECYCLE_PROFILE,
            "case_id": "LC",
            "checkpoint_id": "LC0",
            "predecessor_manifest_sha256": None,
            "source_hashes": {name: "0" * 64 for name in c.LIFECYCLE_SOURCES},
            "bundle_manifest_sha256": c.QUALIFIED_BUNDLE_HASH,
            "fixture_hashes": {name: "0" * 64 for name in c.LIFECYCLE_FIXTURES},
            "input_binding": {
                "registry_sha256": "0" * 64,
                "token_channel": "T",
                "login_channel": "V1",
                "marker": 1,
                "domain_ref": "synthetic-endpoint",
                "hcl_sha256": "0" * 64,
                "lock_sha256": "0" * 64,
                "plan_sha256": None,
            },
            "starting_state": absent,
            "ending_state": dict(absent),
            "service_before": service,
            "service_after": dict(service),
            "commands": [],
            "artifacts": [
                {
                    "logical_class": "fixture",
                    "expected": True,
                    "exists": True,
                    "bytes": 8,
                    "sha256": "0" * 64,
                    "format": "text",
                    "check": "clear",
                    "completeness": "complete",
                    "original_path": "LC/outputs/work/main.tf",
                    "copy_path": "checkpoints/LC0/outputs/work/main.tf",
                    "copy_sha256": "0" * 64,
                    "mirror_target": None,
                    "mirror_target_sha256": None,
                }
            ],
            "producer_windows": [
                {
                    "producer_id": owner,
                    "producer_epoch": "unit-" + owner,
                    "first_seq": 1,
                    "final_seq": 1,
                    "produced": 1,
                    "delivered": 1,
                    "lost": 0,
                    "original_sha256": "0" * 64,
                    "original_bytes": 100,
                }
                for owner in c.PRODUCERS
            ],
            "counts": c.counters(False),
            "uncertainty": c.uncertainties(False),
            "validity": "valid",
            "omission": "pass",
            "sealed": True,
        }
        return value

    def test_checkpoint_exact_keys_predecessor_identity_copy_and_required_loss(
        self,
    ) -> None:
        import contract as c

        value = c.mapping(cast(c.JSON, self.checkpoint()))
        self.assertIs(c.validate_checkpoint(value), value)
        self.assertEqual(set(value), set(c.CHECKPOINT_KEYS))
        for defect in (
            "extra",
            "predecessor",
            "mixed_profile",
            "source_scope",
            "copy_hash",
            "copy_path",
            "window_loss",
            "window_bool",
            "empty_resources",
            "unsealed",
        ):
            broken = c.mapping(c.strict_json(c.encode(value)))
            artifact = c.mapping(c.sequence(broken["artifacts"])[0])
            window = c.mapping(c.sequence(broken["producer_windows"])[0])
            if defect == "extra":
                broken["unknown"] = None
            elif defect == "predecessor":
                broken["predecessor_manifest_sha256"] = "1" * 64
            elif defect == "mixed_profile":
                broken["evidence_profile"] = c.PROFILE
            elif defect == "source_scope":
                c.mapping(broken["source_hashes"]).pop(c.LIFECYCLE_FIXTURES[0])
            elif defect == "copy_hash":
                artifact["copy_sha256"] = "1" * 64
            elif defect == "copy_path":
                artifact["copy_path"] = "LC/outputs/work/main.tf"
            elif defect == "window_loss":
                window["lost"] = 1
            elif defect == "window_bool":
                window["produced"] = True
            elif defect == "empty_resources":
                c.mapping(broken["ending_state"])["format"] = "tfstate_v4"
            else:
                broken["sealed"] = False
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_checkpoint(broken)

    def test_checkpoint_clone_exec_reap_and_two_stream_completion(self) -> None:
        import contract as c
        from isolation import verify_checkpoint_completion

        lifetime: c.Record = {
            "all_tracees_reaped": True,
            "exits": [{"process_ref": "process-" + str(i)} for i in range(10)],
            "execs": [{"process_ref": "process-0"}],
        }
        events: list[c.Record] = []
        for owner, kind, count in (
            ("supervisor", "process_start", 11),
            ("supervisor", "process_reaped", 10),
            ("supervisor", "process_end", 1),
            ("capture", "capture_ready", 1),
            ("capture", "capture_end", 1),
            ("capture", "thread_joined", 2),
        ):
            events.extend({"producer_id": owner, "kind": kind} for _ in range(count))
        verify_checkpoint_completion(events, lifetime)
        for index in range(len(events)):
            with self.subTest(missing=index), self.assertRaises(c.Invalid):
                verify_checkpoint_completion(
                    events[:index] + events[index + 1 :], lifetime
                )
            with self.subTest(duplicate=index), self.assertRaises(c.Invalid):
                verify_checkpoint_completion([*events, events[index]], lifetime)
        defects: list[c.Record] = [
            {"all_tracees_reaped": False},
            {"exits": [{"process_ref": "same"} for _ in range(10)]},
            {"execs": []},
        ]
        for defect in defects:
            with self.assertRaises(c.Invalid):
                verify_checkpoint_completion(events, {**lifetime, **defect})


if __name__ == "__main__":
    unittest.main()
