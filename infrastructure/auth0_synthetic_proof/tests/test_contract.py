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
            self.assertEqual(c.parse_cli(normal), (bundle, root / "new"))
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
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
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
                patch.object(c, "source_inventory", return_value={}),
                patch.object(
                    c,
                    "parse_cli",
                    side_effect=[
                        (root / "bundle", root / "run"),
                        c.Invalid("guard"),
                        c.Invalid("guard"),
                    ],
                ),
                patch.object(c, "correction_ledger_path", return_value=ledger_path),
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


if __name__ == "__main__":
    unittest.main()
