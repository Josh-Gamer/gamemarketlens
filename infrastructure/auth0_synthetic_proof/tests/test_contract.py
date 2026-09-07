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
    for name in (
        "contract",
        "isolation",
        "artifact_scan",
        "synthetic_api",
        "worker",
        "run_proof",
    ):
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

        self.assertEqual(
            set(c.SUITE_CONTRACTS), {c.SUITE, c.LIFECYCLE_SUITE, c.C5_SUITE}
        )
        self.assertIs(c.SUITE_CONTRACTS[c.SUITE], c.LEGACY_CONTRACT)
        self.assertIs(c.SUITE_CONTRACTS[c.LIFECYCLE_SUITE], c.LIFECYCLE_SUITE_CONTRACT)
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


class C5ContractTests(unittest.TestCase):
    def test_exact_topology_commands_windows_and_overlapping_caps(self) -> None:
        import contract as c

        self.assertEqual(c.C5_SUITE_CONTRACT.cases, (*c.CASE_IDS, "LC", *c.C5_CASES))
        self.assertEqual(
            (c.C5_SUITE_CONTRACT.grant, c.C5_SUITE_CONTRACT.directory),
            (
                "secret-response-c5-repair-2-native-v1",
                "gmi-auth0-secret-response-c5-repair-2-v1",
            ),
        )
        self.assertEqual(c.C5_SOURCES, c.LIFECYCLE_SOURCES)
        self.assertEqual((len(c.SOURCE_FILES), len(c.C5_SOURCES)), (11, 13))
        self.assertEqual((len(c.C5_COMMANDS), len(c.C5_CHECKPOINT_IDS)), (100, 104))
        for case in c.C5_CASES:
            rows = [row for row in c.C5_COMMANDS if row.case_id == case]
            self.assertEqual(
                [sum(row.stage == stage for row in rows) for stage in c.C5_STAGES],
                [10, 5, 5, 5],
            )
            self.assertEqual(
                [row.checkpoint for row in rows if row.expected_exit == 2],
                [case + "_B_plan", case + "_U_plan"],
            )
            self.assertEqual(
                [row.command for row in rows],
                list(c.COMMAND_IDS)
                + ["plan", "show_plan", "apply", "show_state", "output"] * 3,
            )
            self.assertEqual(
                sum(len(c.C5_WINDOWS.get(row.checkpoint, ())) for row in rows), 15
            )
            self.assertEqual(
                sum(
                    step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                    for row in rows
                    for step in c.C5_WINDOWS.get(row.checkpoint, ())
                ),
                4,
            )
            for stage, filename, flag in (
                ("B", "c5-b-bootstrap.tfplan", "-refresh=false"),
                ("N", "c5-n-same.tfplan", "-refresh=true"),
                ("R", "c5-r-refresh.tfplan", "-refresh-only"),
                ("U", "c5-u-advance.tfplan", "-refresh=true"),
            ):
                row = c.c5_command(case + "_" + stage + "_plan")
                self.assertEqual(
                    row.arguments,
                    (
                        "plan",
                        "-input=false",
                        "-no-color",
                        "-parallelism=1",
                        flag,
                        "-detailed-exitcode",
                        "-out=" + filename,
                    ),
                )
                self.assertEqual(
                    c.c5_input(stage), ("V2", 2) if stage == "U" else ("V1", 1)
                )
                self.assertEqual(
                    c.c5_command(case + "_" + stage + "_apply").arguments,
                    ("apply", "-input=false", "-no-color", "-parallelism=1", filename),
                )
        self.assertEqual(c.C5_SUITE_CONTRACT.capacity, (187, 254, 60, 23, 52, 0, 1136))
        self.assertEqual(c.C5_CAPS["C5"], (92, 120, 32, 16, 32, 0, 800))
        self.assertEqual(
            tuple(sum(c.C5_CAPS[case][i] for case in c.C5_CASES) for i in range(7)),
            c.C5_CAPS["C5"],
        )
        self.assertEqual(
            c.c5_command_cap("C5C_B_version"),
            dict(zip(c.BUDGET_FIELDS, (0, 0, 0, 0, 0, 0, 8), strict=True)),
        )
        self.assertEqual(
            c.c5_command_cap("C5C_B_apply"),
            dict(zip(c.BUDGET_FIELDS, (8, 12, 2, 3, 2, 0, 8), strict=True)),
        )
        for invalid in ("C5C_N_import", "LC1_apply", "C5C0", True):
            with self.subTest(invalid=invalid), self.assertRaises(c.Invalid):
                c.c5_command(invalid)

    def test_new_packet_and_v4_event_never_enter_old_profiles(self) -> None:
        import contract as c
        from isolation import Journal

        for case in c.C5_CASES:
            packet: c.Record = {
                "suite": c.C5_SUITE,
                "evidence_profile": c.C5_PROFILE,
                "case_id": case,
                "run_id": "unit-c5",
                "mode": "case",
                "source_hashes": {name: "0" * 64 for name in c.C5_SOURCES},
                "peer_port": None,
                "fault": None,
                "command_id": None,
                "checkpoint_id": None,
                "stage_id": None,
                "variant": c.C5_VARIANTS[case],
            }
            self.assertIs(c.packet_suite(packet), c.C5_SUITE_CONTRACT)
            row = c.c5_command(case + "_B_apply")
            engine = {
                **packet,
                "mode": "engine",
                "command_id": "apply",
                "checkpoint_id": row.checkpoint,
                "stage_id": "B",
            }
            c.packet_suite(engine)
            for defect in (
                {"suite": c.LIFECYCLE_SUITE},
                {"evidence_profile": c.LIFECYCLE_PROFILE},
                {"variant": "not_applicable"},
                {"variant": True},
                {"stage_id": "N"},
                {"checkpoint_id": "LC1_apply"},
                {"checkpoint_id": ("C5M" if case != "C5M" else "C5C") + "_B_apply"},
                {"extra": None},
            ):
                with (
                    self.subTest(case=case, defect=defect),
                    self.assertRaises(c.Invalid),
                ):
                    c.packet_suite({**engine, **defect})
            with tempfile.TemporaryDirectory() as folder:
                journal = Journal(
                    Path(folder) / "events.jsonl",
                    "unit-c5",
                    case,
                    "scanner",
                    "family",
                    None,
                    None,
                    suite=c.C5_SUITE_CONTRACT,
                )
                journal.ready("apply", row.checkpoint)
                event = journal.event("artifact_checked")
                c.validate_event(event, c.C5_SUITE_CONTRACT)
                self.assertEqual(
                    (event["stage_id"], event["variant"]), ("B", c.C5_VARIANTS[case])
                )
                for suite in (c.LEGACY_CONTRACT, c.LIFECYCLE_SUITE_CONTRACT):
                    with self.assertRaises(c.Invalid):
                        c.validate_event(event, suite)
                journal.seal()

    def test_all_sixty_responses_reparse_and_effects_keep_real_secret(self) -> None:
        import contract as c
        from artifact_scan import verify_c5_responses
        from synthetic_api import C5API, CLIENT_PATH, CREATE, LifecycleAPI

        observed = 0
        selected = 0
        for case in c.C5_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                base = cast(LifecycleAPI, LifecycleAPITests().fixture(root))
                api = C5API.__new__(C5API)
                api.__dict__.update(base.__dict__)
                api.journal.case_id = case
                api.journal.suite = c.C5_SUITE_CONTRACT
                api.canaries = {
                    name: "gmi_" + name + "_" + str(index) * 48
                    for index, name in enumerate(
                        ("token", "initial_secret", "login_v1", "login_v2"), 1
                    )
                }
                api.response_observations = []
                for row in (item for item in c.C5_COMMANDS if item.case_id == case):
                    api.open_window(row.checkpoint)
                    api.journal.checkpoint = row.checkpoint
                    current: list[c.JSON] = []
                    for step in c.C5_WINDOWS.get(row.checkpoint, ()):
                        method = (
                            "POST"
                            if step == "CREATE"
                            else "GET"
                            if step in ("FULL", "SELECT")
                            else "PATCH"
                        )
                        target = "/api/v2/clients" if step == "CREATE" else CLIENT_PATH
                        if step == "SELECT":
                            target += "?fields=client_id&include_fields=true"
                        body: c.Record = (
                            dict(CREATE)
                            if step == "CREATE"
                            else {"token_endpoint_auth_method": "client_secret_basic"}
                            if step == "METHOD"
                            else {"client_secret": api.canaries["login_v1"]}
                            if step == "SECRET1"
                            else {"client_secret": api.canaries["login_v2"]}
                            if step == "SECRET2"
                            else {}
                        )
                        api.counts["received"] += 1
                        request = "request-" + str(api.counts["received"])
                        status, response = api.handle(
                            method,
                            target,
                            c.encode(body) if body else b"",
                            "connection",
                            request,
                        )
                        raw = c.encode(response)
                        wire = (
                            f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\nContent-Length: {len(raw)}\r\n\r\n"
                        ).encode() + raw
                        path = root / (
                            "response-" + str(api.counts["received"]) + ".http"
                        )
                        path.write_bytes(wire)
                        path.chmod(0o600)
                        api.retain_observation(path, request)
                        current.append(api.response_observations[-1])
                        from artifact_scan import c5_response_observation

                        ordinal = len(current)
                        bad_values: tuple[c.JSON, ...] = (
                            False,
                            0,
                            "null",
                            "wrong-value",
                        )
                        for bad_value in bad_values:
                            incorrect = c.encode(
                                {**response, "client_secret": bad_value}
                            )
                            bad_wire = (
                                f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
                                f"Content-Length: {len(incorrect)}\r\n\r\n"
                            ).encode() + incorrect
                            with (
                                self.subTest(
                                    case=case,
                                    checkpoint=row.checkpoint,
                                    ordinal=ordinal,
                                    bad_value=bad_value,
                                ),
                                self.assertRaises(c.Invalid),
                            ):
                                c5_response_observation(
                                    row.checkpoint,
                                    ordinal,
                                    request,
                                    bad_wire,
                                    api.canaries,
                                )
                        for bad_wire in (
                            wire.replace(b" OK\r\n", b" WRONG\r\n", 1),
                            wire[:-1],
                            wire + b"false",
                        ):
                            with self.assertRaises(c.Invalid):
                                c5_response_observation(
                                    row.checkpoint,
                                    ordinal,
                                    request,
                                    bad_wire,
                                    api.canaries,
                                )
                        metadata = c.mapping(current[-1])
                        self.assertEqual(
                            metadata["response_sha256"], c.sha256(path.read_bytes())
                        )
                        path.chmod(0o400)
                        with self.assertRaises(c.Invalid):
                            verify_c5_responses(
                                root,
                                row.checkpoint,
                                current,
                                api.canaries,
                                complete=False,
                            )
                        path.chmod(0o600)
                        api.counts["completed"] += 1
                        observed += 1
                        selected += step == "SELECT"
                    self.assertEqual(
                        verify_c5_responses(
                            root, row.checkpoint, current, api.canaries
                        ),
                        current,
                    )
                    api.drain_window()
                self.assertEqual(
                    (api.counts["received"], api.counts["effects"]), (15, 4)
                )
                self.assertEqual(len(api.response_observations), 15)
                self.assertEqual(api.binding()["secret_channel"], "V2")
                for revision, name in (
                    (1, "initial_secret"),
                    (2, "initial_secret"),
                    (3, "login_v1"),
                    (4, "login_v2"),
                ):
                    original = c.mapping(
                        c.strict_json(
                            (root / ("effect-" + str(revision) + ".json")).read_bytes()
                        )
                    )
                    self.assertEqual(original["client_secret"], api.canaries[name])
                    self.assertNotIn("signing_keys", original)
        self.assertEqual((observed, selected, observed - selected), (60, 8, 52))


class LifecycleSchemaTests(unittest.TestCase):
    """The old logical checkpoint and summary schemas remain independently strict."""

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


class C5ResultTests(unittest.TestCase):
    """Finite C5 records are tested without a provider, listener or native grant."""

    def stage(self, case: str, stage: str, *, unstarted: bool = False) -> object:
        import contract as c

        rows = [
            row for row in c.C5_COMMANDS if row.case_id == case and row.stage == stage
        ]
        http, effects = {"B": (6, 3), "N": (2, 0), "R": (2, 0), "U": (5, 1)}[stage]
        fixture = cast(c.Record, SummaryLedgerTypeTests().fixture())
        observation = c.mapping(
            c.mapping(c.sequence(fixture["cases"])[1])["observation"]
        )
        observation["source_expectations"] = {
            "label": "source_derived",
            "http": http,
            "effects": effects,
        }
        values = c.counters(not unstarted)
        if not unstarted:
            values.update(
                {
                    "received": http,
                    "admitted": http,
                    "completed": http,
                    "effects": effects,
                    "tls_connections": http,
                }
            )
        return {
            "id": case + "_" + stage,
            "stage_id": stage,
            "validity": "invalid" if unstarted else "valid",
            "operation_result": "blocked" if unstarted else "pass",
            "omission": "blocked" if unstarted else "pass",
            "completion_state": "not_started" if unstarted else "complete",
            "artifact_completeness": "not_started" if unstarted else "complete",
            "control_result": ("blocked" if unstarted else "pass")
            if case == "C5C"
            else "not_applicable",
            "expected_exit": [c.c5_expected_exit(row) for row in rows],
            "actual_exit": [
                c.c5_expected_exit(row, not_started=unstarted) for row in rows
            ],
            "request_counts": values,
            "uncertainty": c.uncertainties(not unstarted),
            "safe_findings": ["c5_not_started" if unstarted else "c5_complete"],
            "observation": None if unstarted else observation,
            "checkpoint_ids": []
            if unstarted
            else [
                *((case + "0",) if stage == "B" else ()),
                *(row.checkpoint for row in rows),
            ],
        }

    def test_all_stage_success_and_unstarted_closed_records(self) -> None:
        import contract as c

        for case in c.C5_CASES:
            for stage in c.C5_STAGES:
                for unstarted in (False, True):
                    with self.subTest(case=case, stage=stage, unstarted=unstarted):
                        value = cast(
                            c.Record, self.stage(case, stage, unstarted=unstarted)
                        )
                        self.assertIs(c.validate_c5_result(value, case, stage), value)
                        self.assertEqual(len(value), 15)
                        for field in (
                            "unknown",
                            "stages",
                            "variant",
                            "response_observations",
                        ):
                            with self.assertRaises(c.Invalid):
                                c.validate_c5_result(
                                    {**value, field: None}, case, stage
                                )

    def test_stage_complete_negative_incomplete_and_required_unknowns(self) -> None:
        import contract as c

        for case in c.C5_CASES:
            value = cast(c.Record, self.stage(case, "N"))
            rows = [
                row for row in c.C5_COMMANDS if row.case_id == case and row.stage == "N"
            ]
            value.update(
                {
                    "operation_result": "fail",
                    "omission": "blocked",
                    "completion_state": "stopped",
                    "safe_findings": ["c5_operation_mismatch"],
                    "control_result": "fail" if case == "C5C" else "not_applicable",
                    "checkpoint_ids": [rows[0].checkpoint],
                    "actual_exit": [
                        {
                            "command_id": rows[0].checkpoint,
                            "exit": 1,
                            "signal": None,
                            "not_started": False,
                        },
                        *(
                            c.c5_expected_exit(row, not_started=True)
                            for row in rows[1:]
                        ),
                    ],
                }
            )
            self.assertIs(c.validate_c5_result(value, case, "N"), value)
            for count in (None, True, -1, 1.0):
                broken = c.mapping(c.strict_json(c.encode(value)))
                c.mapping(broken["request_counts"])["received"] = count
                with self.subTest(case=case, count=count), self.assertRaises(c.Invalid):
                    c.validate_c5_result(broken, case, "N")
            value.update(
                {
                    "validity": "invalid",
                    "artifact_completeness": "incomplete",
                    "observation": None,
                    "safe_findings": ["c5_evidence_incomplete"],
                    "control_result": "blocked" if case == "C5C" else "not_applicable",
                }
            )
            c.mapping(value["request_counts"])["received"] = None
            value["uncertainty"] = c.uncertainties(True) + [
                {
                    "field": field,
                    "scope": case + "_N",
                    "reason": "required_evidence_unavailable",
                }
                for field in ("received", "observation")
            ]
            self.assertIs(c.validate_c5_result(value, case, "N"), value)
            with self.assertRaises(c.Invalid):
                c.validate_c5_result({**value, "omission": "pass"}, case, "N")
            with self.assertRaises(c.Invalid):
                c.validate_c5_result(
                    {**value, "uncertainty": c.uncertainties(True)}, case, "N"
                )

    def test_case_unstarted_is_not_a_pass_or_an_observed_exit(self) -> None:
        import contract as c

        for case in c.C5_CASES:
            stages: list[c.JSON] = [
                cast(c.Record, self.stage(case, stage, unstarted=True))
                for stage in c.C5_STAGES
            ]
            first = c.mapping(stages[0])
            value = {key: first[key] for key in c.C5_BASE_RESULT_KEYS}
            value.update(
                {
                    "id": case,
                    "variant": c.C5_VARIANTS[case],
                    "operation_result": "blocked",
                    "completion_state": "not_started",
                    "stages": stages,
                    "response_observations": [],
                    "expected_exit": [
                        item
                        for stage in stages
                        for item in c.sequence(c.mapping(stage)["expected_exit"])
                    ],
                    "actual_exit": [
                        item
                        for stage in stages
                        for item in c.sequence(c.mapping(stage)["actual_exit"])
                    ],
                }
            )
            self.assertIs(c.validate_c5_result(value, case), value)
            broken = c.mapping(c.strict_json(c.encode(value)))
            c.sequence(broken["stages"]).reverse()
            with self.assertRaises(c.Invalid):
                c.validate_c5_result(broken, case)
            broken = c.mapping(c.strict_json(c.encode(value)))
            c.mapping(c.sequence(broken["actual_exit"])[-1]).update(
                {
                    "exit": 0,
                    "not_started": False,
                }
            )
            with self.assertRaises(c.Invalid):
                c.validate_c5_result(broken, case)

    def test_stage_prefix_counter_source_and_control_rejections(self) -> None:
        import contract as c

        for defect in (
            "stage",
            "skip",
            "count",
            "source",
            "control",
            "client",
            "unknown",
        ):
            value = cast(c.Record, self.stage("C5C", "U"))
            observation = c.mapping(value["observation"])
            if defect == "stage":
                value["stage_id"] = "N"
            elif defect == "skip":
                c.mapping(c.sequence(value["actual_exit"])[0]).update(
                    {
                        "exit": None,
                        "not_started": True,
                    }
                )
            elif defect == "count":
                c.mapping(value["request_counts"])["effects"] = 2
            elif defect == "source":
                c.mapping(observation["source_expectations"])["http"] = True
            elif defect == "control":
                value["control_result"] = "not_applicable"
            elif defect == "client":
                c.mapping(observation["client_stage_counts"])[c.CLIENT_STAGES[0]] = 0
            else:
                value["request_counts"] = {
                    **c.mapping(value["request_counts"]),
                    "extra": 0,
                }
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_c5_result(value, "C5C", "U")

    def run_record(self) -> object:
        import contract as c

        suite = c.C5_SUITE_CONTRACT
        endpoint: c.Record = {
            "ip": "127.0.0.1",
            "port": 12345,
            "socket_inode": 12,
            "owner_pid": 123,
            "certificate_sha256": "3" * 64,
        }
        identity: c.Record = {
            "uid": 1000,
            "gid": 1000,
            "capabilities_zero": True,
            "no_new_privs": True,
            "loopback_only": True,
            "no_default_route": True,
            "pid1_reaper": True,
            "namespaces": {
                name: name + ":[123]"
                for name in ("user", "mnt", "pid", "net", "ipc", "uts")
            },
        }
        hashes: c.Record = {name: "1" * 64 for name in c.C5_SOURCES}
        return {
            "schema": suite.run_schema,
            "evidence_profile": suite.profile,
            "suite": suite.suite,
            "source_commit": suite.baseline,
            "source_file_hashes": hashes,
            "bundle_manifest_hash": c.QUALIFIED_BUNDLE_HASH,
            "case_ids": list(suite.cases),
            "isolation_check_results": [identity for _ in suite.cases],
            "endpoint": endpoint,
            "artifact_expectations": {case: [] for case in suite.cases},
            "budgets": c.suite_budgets(suite),
            "grant_binding": {
                "grant": suite.grant,
                "baseline": suite.baseline,
                "contract_blob": c.C5_CONTRACT_BLOB,
                "source_hashes": hashes,
                "bundle_manifest_hash": c.QUALIFIED_BUNDLE_HASH,
            },
            "checkpoint_ids": list(c.CHECKPOINT_IDS),
            "checkpoint_manifests": {name: "2" * 64 for name in c.CHECKPOINT_IDS},
            "c5_checkpoint_ids": list(c.C5_CHECKPOINT_IDS),
            "c5_checkpoint_manifests": {name: "2" * 64 for name in c.C5_CHECKPOINT_IDS},
            "case_endpoints": {case: endpoint for case in c.C5_CASES},
            "completion_state": "complete",
            "terminal_ref": "terminal.json",
        }

    def test_run_sorted_json_roundtrip_and_every_checkpoint_prefix(self) -> None:
        import contract as c

        suite = c.C5_SUITE_CONTRACT
        value = cast(c.Record, self.run_record())
        encoded = c.mapping(c.strict_json(c.encode(value)))
        self.assertNotEqual(
            list(c.mapping(encoded["c5_checkpoint_manifests"])),
            list(c.C5_CHECKPOINT_IDS),
        )
        self.assertEqual(c.validate_run(encoded, suite), value)
        for count in range(len(suite.checkpoint_ids) + 1):
            prefix = suite.checkpoint_ids[:count]
            broken = c.mapping(c.strict_json(c.encode(value)))
            broken["completion_state"] = "stopped"
            broken["checkpoint_manifests"] = {
                name: "2" * 64 for name in prefix if name in c.CHECKPOINT_IDS
            }
            broken["c5_checkpoint_manifests"] = {
                name: "2" * 64 for name in prefix if name in c.C5_CHECKPOINT_IDS
            }
            selected = [case for case in c.C5_CASES if case + "0" in prefix]
            broken["case_endpoints"] = {
                case: c.mapping(value["case_endpoints"])[case] for case in selected
            }
            self.assertEqual(
                c.validate_run(c.strict_json(c.encode(broken)), suite), broken
            )
            if 1 < count < len(suite.checkpoint_ids):
                field = (
                    "c5_checkpoint_manifests" if count > 35 else "checkpoint_manifests"
                )
                c.mapping(broken[field])[suite.checkpoint_ids[count]] = "2" * 64
                c.mapping(broken[field]).pop(suite.checkpoint_ids[count - 1])
                with self.subTest(count=count), self.assertRaises(c.Invalid):
                    c.validate_run(broken, suite)
        for old_suite in (c.LEGACY_CONTRACT, c.LIFECYCLE_SUITE_CONTRACT):
            with self.assertRaises(c.Invalid):
                c.validate_run(value, old_suite)
        run_defects: tuple[c.Record, ...] = (
            {"terminal_ref": "../terminal.json"},
            {"contract_blob": "0" * 40},
            {"c5_checkpoint_ids": list(reversed(c.C5_CHECKPOINT_IDS))},
            {"completion_state": "verified_complete"},
            {"case_endpoints": {}},
        )
        for defect in run_defects:
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_run({**value, **defect}, suite)

    def test_terminal_complete_negative_unknown_and_hash_separation(self) -> None:
        import contract as c

        value: c.Record = {
            "schema": c.C5_TERMINAL_SCHEMA,
            "suite": c.C5_SUITE,
            "evidence_profile": c.C5_PROFILE,
            "run_id": "unit-terminal",
            "status": "valid_pass",
            "stopped_at": None,
            "reason": "c5_complete",
            "operation_result": "pass",
            "omission": "pass",
            "evidence_complete": True,
            "counts": {
                "received": 85,
                "tls_connections": 90,
                "tls_failures": 5,
                "effects": 23,
                "additional_received": 0,
                "reconciliations": 0,
                "plugin_connections": 100,
            },
            "unknown_fields": [],
            "completed_checkpoints": list(c.C5_SUITE_CONTRACT.checkpoint_ids),
            "unstarted_commands": [],
            "termination_refs": [
                name + "/outer-lifetime.json"
                for name in (
                    "Q0-peer",
                    "Q0",
                    "Q3",
                    "Q4-server_sequence",
                    "Q4-capture_loss",
                    "Q4-lifetime_overflow",
                    "Q4-stubborn",
                    "Q2",
                    "Q1",
                    "LC",
                    *c.C5_CASES,
                )
            ],
            "run_sha256": "1" * 64,
            "summary_sha256": "2" * 64,
        }
        self.assertEqual(c.validate_c5_terminal(c.strict_json(c.encode(value))), value)
        value.update(
            {
                "status": "valid_fail",
                "stopped_at": "C5C_N_plan",
                "reason": "c5_operation_mismatch",
                "operation_result": "fail",
                "omission": "blocked",
            }
        )
        with self.assertRaises(c.Invalid):
            c.validate_c5_terminal(value)
        stop = c.C5_SUITE_CONTRACT.checkpoint_ids.index("C5C_N_plan")
        prefix = c.C5_SUITE_CONTRACT.checkpoint_ids[: stop + 1]
        command_stop = c.C5_ALL_COMMAND_IDS.index("C5C_N_plan")
        value.update(
            {
                "completed_checkpoints": list(prefix),
                "unstarted_commands": list(c.C5_ALL_COMMAND_IDS[command_stop + 1 :]),
                "termination_refs": [
                    name + "/outer-lifetime.json"
                    for name in c.C5_TERMINATION_CASES[:11]
                ],
                "counts": {**c.mapping(value["counts"]), "received": 33, "effects": 10},
            }
        )
        self.assertIs(c.validate_c5_terminal(value), value)
        for field in (
            "completed_checkpoints",
            "unstarted_commands",
            "termination_refs",
        ):
            broken_list = c.sequence(value[field])
            if broken_list:
                with self.subTest(field=field), self.assertRaises(c.Invalid):
                    c.validate_c5_terminal(
                        {**value, field: broken_list + [broken_list[0]]}
                    )
        broken = {**value, "run_sha256": None}
        with self.assertRaises(c.Invalid):
            c.validate_c5_terminal(broken)
        value.update(
            {
                "status": "invalid",
                "reason": "c5_evidence_incomplete",
                "evidence_complete": False,
                "run_sha256": None,
                "counts": {**c.mapping(value["counts"]), "received": None},
                "unknown_fields": ["received"],
            }
        )
        self.assertIs(c.validate_c5_terminal(value), value)
        terminal_defects: tuple[c.Record, ...] = (
            {"status": "valid_pass"},
            {"evidence_complete": True},
            {"unknown_fields": []},
            {"omission": "pass"},
            {"terminal_sha256": "3" * 64},
            {"stopped_at": "../unsafe"},
            {"stopped_at": "C5C_B_apply"},
            {"unstarted_commands": []},
            {"counts": {**c.mapping(value["counts"]), "effects": True}},
            {"counts": {**c.mapping(value["counts"]), "effects": -1}},
        )
        for defect in terminal_defects:
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_c5_terminal({**value, **defect})


class C5RunnerTests(unittest.TestCase):
    """Exercise C5 admission, runner projections and publication with isolated doubles."""

    def test_exact_c5_environment_and_distinct_four_channel_inputs(self) -> None:
        import contract as c
        from worker import c5_environment

        values = {
            name: "gmi_" + name + "_" + str(i) * 48
            for i, name in enumerate(
                ("token", "initial_secret", "login_v1", "login_v2"), 1
            )
        }
        common = {
            "PATH": "/toolchain/bin",
            "HOME": "/evidence/outputs/home",
            "TMPDIR": "/evidence/outputs/tmp",
            "LANG": "C.UTF-8",
            "TF_DATA_DIR": "/evidence/outputs/tfdata",
            "TF_IN_AUTOMATION": "1",
            "TF_INPUT": "0",
            "CHECKPOINT_DISABLE": "1",
            "TF_CLI_CONFIG_FILE": "/evidence/inputs/terraform.rc",
            "SSL_CERT_FILE": "/evidence/inputs/ca.pem",
            "SSL_CERT_DIR": "/evidence/inputs/empty-cert-dir",
            "TF_VAR_domain": "127.0.0.1:12345",
            "TF_VAR_provisioning_token": values["token"],
        }
        for stage in c.C5_STAGES:
            expected = {
                **common,
                "TF_VAR_login_secret": values[
                    "login_v2" if stage == "U" else "login_v1"
                ],
                "TF_VAR_credential_version": "2" if stage == "U" else "1",
            }
            actual = c5_environment(stage, 12345, values)
            self.assertEqual(len(actual), 15)
            self.assertEqual(actual, expected)
        for port in (True, 0, 65536):
            with self.assertRaises(c.Invalid):
                c5_environment("B", port, values)
        for defect in (
            {**values, "same_marker_changed": "unapproved"},
            {**values, "login_v2": values["login_v1"]},
            {**values, "token": "wrong"},
        ):
            with self.assertRaises(c.Invalid):
                c5_environment("B", 12345, defect)
        with self.assertRaises(c.Invalid):
            c5_environment("LC1", 12345, values)

    def test_c5_ledger_projects_once_and_never_reopens_complete_negative(self) -> None:
        from unittest.mock import patch

        import contract as c
        from isolation import Journal

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = LifecycleContractTests().ledger_fixture(root)
            suite = c.C5_SUITE_CONTRACT
            path.write_bytes(c.encode(c.empty_budget(suite)))
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, suite)
                with self.assertRaises(BlockingIOError):
                    c.BudgetLedger(path, suite)
                ledger.reserve(
                    "unit-c5",
                    root / "run",
                    {name: "0" * 64 for name in c.C5_SOURCES},
                    bundle,
                )
                assert ledger.current is not None
                # Unit-only already-sealed compatibility prefix; no native evidence.
                ledger.current["checkpoint_manifests"] = {
                    name: "1" * 64 for name in (*c.CHECKPOINT_IDS, "C5C0")
                }
                with self.assertRaises(c.Invalid):
                    ledger.admit_command("C5C", "C5C_B_fmt")
                ledger.admit_command("C5C", "C5C_B_version")
                with self.assertRaises(c.Invalid):
                    ledger.admit_command("C5C", "C5C_B_version")
                journal = Journal(
                    root / "events.jsonl",
                    "unit-c5",
                    "C5C",
                    "supervisor",
                    "family",
                    None,
                    None,
                    suite=suite,
                )
                journal.ready("version", "C5C_B_version")
                event = journal.event("ipc_open", connection="connection")
                self.assertTrue(ledger.observe(event))
                self.assertFalse(ledger.observe(event))
                groups = c.mapping(ledger.current["group_observed"])
                self.assertEqual(ledger.counts["plugin_connections"], 1)
                for group in ("C5", "C5C", "C5C_B"):
                    self.assertEqual(c.mapping(groups[group])["plugin_connections"], 1)
                for group in ("compatibility", "LC", "C5C_N", "C5M"):
                    self.assertEqual(c.mapping(groups[group])["plugin_connections"], 0)
                with self.assertRaises(c.Invalid):
                    ledger.observe({**event, "connection_ref": "changed"})
                ledger.quarantine(counts_complete=True)
                retained = ledger.status_projection()
                self.assertEqual(retained["status"], "quarantined")
                self.assertEqual(retained["unknown_totals"], [])
                self.assertEqual(retained["reserved"], suite.limits)
                self.assertIsNone(retained["final_evidence"])
                journal.seal()
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, suite)

    def test_c5_ledger_persistence_failures_keep_full_reservation(self) -> None:
        from unittest.mock import patch

        import contract as c

        for phase in ("reserve", "quarantine"):
            for target in ("fsync", "replace", "sync_directory"):
                with (
                    self.subTest(phase=phase, target=target),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    path, bundle = LifecycleContractTests().ledger_fixture(root)
                    suite = c.C5_SUITE_CONTRACT
                    path.write_bytes(c.encode(c.empty_budget(suite)))
                    with patch.object(
                        c,
                        "QUALIFIED_BUNDLE_HASH",
                        c.sha256((bundle / "bundle.json").read_bytes()),
                    ):
                        ledger = c.BudgetLedger(path, suite)
                        if phase == "quarantine":
                            ledger.reserve(
                                "unit-c5",
                                root / "run",
                                {name: "0" * 64 for name in c.C5_SOURCES},
                                bundle,
                            )
                        owner = c if target == "sync_directory" else os
                        with (
                            patch.object(
                                owner,
                                target,
                                side_effect=OSError("unit_atomic_failure"),
                            ),
                            self.assertRaises(OSError),
                        ):
                            if phase == "reserve":
                                ledger.reserve(
                                    "unit-c5",
                                    root / "run",
                                    {name: "0" * 64 for name in c.C5_SOURCES},
                                    bundle,
                                )
                            else:
                                ledger.quarantine()
                        assert ledger.current is not None
                        self.assertEqual(ledger.current["reserved"], suite.limits)
                        self.assertIsNone(ledger.current["final_evidence"])
                        ledger.close()
                        with self.assertRaises(c.Invalid):
                            c.BudgetLedger(path, suite)

    def test_c5_physical_settlement_and_failed_publication(self) -> None:
        from collections.abc import Callable
        from unittest.mock import patch

        import contract as c
        from isolation import write_private

        # Only schema parsing is doubled here; real cross-record reconciliation,
        # every-file hashing, fsync and final ledger publication remain active.
        for defect in ("none", "terminal", "cap", "overlap", "missing", "link", "save"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path, bundle = LifecycleContractTests().ledger_fixture(root)
                suite = c.C5_SUITE_CONTRACT
                path.write_bytes(c.encode(c.empty_budget(suite)))
                sources: c.Record = {name: "1" * 64 for name in c.C5_SOURCES}
                evidence = root / "unit-settlement"
                with patch.object(
                    c,
                    "QUALIFIED_BUNDLE_HASH",
                    c.sha256((bundle / "bundle.json").read_bytes()),
                ):
                    ledger = c.BudgetLedger(path, suite)
                    ledger.reserve("unit-c5", evidence, sources, bundle)
                assert ledger.current is not None
                current = ledger.current
                evidence.mkdir(mode=0o700)
                (evidence / "checkpoints").mkdir(mode=0o700)
                manifests: c.Record = {}
                for checkpoint in suite.checkpoint_ids:
                    target = evidence / "checkpoints" / checkpoint
                    target.mkdir(mode=0o700)
                    raw = c.encode(
                        {
                            "run_id": "unit-c5",
                            "source_hashes": sources,
                            "omission": "pass",
                        }
                    )
                    write_private(target / "manifest.json", raw)
                    write_private(target / "input-registry.json", b"{}")
                    manifests[checkpoint] = c.sha256(raw)
                write_private(evidence / "checkpoints/initial-registry.json", b"{}")
                for case in c.C5_TERMINATION_CASES:
                    target = evidence / case
                    target.mkdir(mode=0o700)
                    write_private(target / "result.json", b"{}")
                    write_private(
                        target / "outer-lifetime.json",
                        c.encode(
                            {
                                "all_owned_dead": True,
                                "reap_complete": True,
                                "namespace_identified": True,
                            }
                        ),
                    )
                groups = c.mapping(current["group_observed"])
                admissions: list[c.JSON] = []
                observed: c.Record = {field: 0 for field in c.BUDGET_FIELDS}
                window: tuple[str, ...]
                owners: tuple[str, ...]
                for command in c.C5_ALL_COMMAND_IDS:
                    if command.startswith("C5"):
                        row = c.c5_command(command)
                        case, stage, operation = row.case_id, row.stage, row.command
                        window = c.C5_WINDOWS.get(command, ())
                        actual = c.c5_expected_exit(row)
                        owners = ("C5", case, case + "_" + stage)
                    elif command.startswith("LC"):
                        lc = c.lifecycle_command(command)
                        case, stage, operation = "LC", lc.stage, lc.command
                        window = c.LIFECYCLE_WINDOWS.get(command, ())
                        actual = {
                            "command_id": command,
                            "exit": lc.expected_exit,
                            "signal": None,
                            "not_started": False,
                        }
                        owners = ("LC", stage)
                    else:
                        case, operation = command.split("_", 1)
                        window = (
                            ("CREATE", "METHOD", "SECRET1", "GET", "GET", "GET")
                            if command == "Q1_apply"
                            else ()
                        )
                        actual = {
                            "command_id": command,
                            "exit": 0,
                            "signal": None,
                            "not_started": False,
                        }
                        owners = ("compatibility",)
                    counts: c.Record = {field: 0 for field in c.BUDGET_FIELDS}
                    counts["received"] = len(window)
                    counts["effects"] = sum(
                        step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                        for step in window
                    )
                    for field in c.BUDGET_FIELDS:
                        observed[field] = c.integer(observed[field]) + c.integer(
                            counts[field]
                        )
                        for group in owners:
                            projected = c.mapping(groups[group])
                            projected[field] = c.integer(projected[field]) + c.integer(
                                counts[field]
                            )
                    admissions.append(
                        {
                            "case_id": case,
                            "checkpoint_id": command,
                            "command_id": operation,
                            "status": "complete",
                            "observed": counts,
                            "actual_exit": actual,
                            "manifest_sha256": manifests.get(command),
                            "registry_sha256": None,
                        }
                    )
                current.update(
                    {
                        "checkpoint_admissions": admissions,
                        "checkpoint_manifests": manifests,
                        "observed": observed,
                    }
                )
                ledger.counts.update(observed)
                run: c.Record = {
                    "grant_binding": {
                        "source_hashes": sources,
                        "baseline": suite.baseline,
                    },
                    "completion_state": "complete",
                    "checkpoint_manifests": {
                        name: manifests[name] for name in c.CHECKPOINT_IDS
                    },
                    "c5_checkpoint_manifests": {
                        name: manifests[name] for name in c.C5_CHECKPOINT_IDS
                    },
                }
                raw_run = c.encode(run)
                raw_summary = c.encode(
                    {
                        "completion_state": "complete",
                        "grant_status": ledger.status_projection(),
                    }
                )
                write_private(evidence / "run.json", raw_run)
                write_private(evidence / "summary.json", raw_summary)
                write_private(
                    evidence / "terminal.json",
                    c.encode(
                        {
                            "status": "valid_pass",
                            "run_id": "unit-c5",
                            "counts": observed,
                            "unstarted_commands": [],
                            "run_sha256": "0" * 64
                            if defect == "terminal"
                            else c.sha256(raw_run),
                            "summary_sha256": c.sha256(raw_summary),
                        }
                    ),
                )
                write_private(evidence / "one.txt", b"independent physical copy")
                if defect == "link":
                    os.link(evidence / "one.txt", evidence / "two.txt")
                else:
                    write_private(evidence / "two.txt", b"independent physical copy")
                if defect in ("cap", "overlap"):
                    c.mapping(groups["C5C_N"])["received"] = 5 if defect == "cap" else 3
                elif defect == "missing":
                    (evidence / "C5E/result.json").unlink()
                original_save = ledger.save

                def publish(
                    selected: str = defect,
                    entry: c.Record = current,
                    save: Callable[[], None] = original_save,
                ) -> None:
                    if selected == "save" and entry["status"] == "verified_complete":
                        raise OSError("unit_final_publication")
                    save()

                with (
                    patch.object(
                        c,
                        "validate_run",
                        side_effect=lambda value, selected: c.mapping(value),
                    ),
                    patch.object(
                        c,
                        "validate_summary",
                        side_effect=lambda value, selected: c.mapping(value),
                    ),
                    patch.object(
                        c,
                        "validate_checkpoint",
                        side_effect=lambda value, **kwargs: c.mapping(value),
                    ),
                    patch.object(
                        c,
                        "validate_c5_terminal",
                        side_effect=lambda value: c.mapping(value),
                    ),
                    patch.object(ledger, "save", side_effect=publish),
                ):
                    if defect == "none":
                        ledger.complete(observed)
                        self.assertEqual(current["status"], "verified_complete")
                        self.assertIs(current["counts_complete"], True)
                        self.assertEqual(
                            current["reserved"], {field: 0 for field in c.BUDGET_FIELDS}
                        )
                        self.assertEqual(current["unknown_totals"], [])
                        final = c.mapping(current["final_evidence"])
                        physical = {
                            item.relative_to(evidence).as_posix(): c.sha256(
                                item.read_bytes()
                            )
                            for item in evidence.rglob("*")
                            if item.is_file()
                        }
                        self.assertEqual(final, physical)
                        self.assertIn("one.txt", final)
                        self.assertIn("two.txt", final)
                        self.assertEqual(final["one.txt"], final["two.txt"])
                        self.assertEqual((evidence / "run.json").read_bytes(), raw_run)
                        self.assertEqual(
                            (evidence / "summary.json").read_bytes(), raw_summary
                        )
                    else:
                        with self.assertRaises((c.Invalid, OSError)):
                            ledger.complete(observed)
                        self.assertEqual(current["reserved"], suite.limits)
                        self.assertIsNone(current["final_evidence"])
                        if defect == "save":
                            self.assertEqual(current["status"], "quarantined")
                            self.assertIs(current["counts_complete"], False)
                            self.assertEqual(
                                current["unknown_totals"], list(c.BUDGET_FIELDS)
                            )
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, suite)

    def case_evidence(self, case: str) -> tuple[object, object, object]:
        """Build isolated case projections without a provider or native grant."""
        import contract as c

        checkpoints: dict[str, c.Record] = {
            case + "0": {
                "validity": "valid",
                "sealed": True,
                "omission": "pass",
                "operation_result": "pass",
                "counts": c.counters(False),
                "response_observations": [],
            }
        }
        admissions: list[c.JSON] = []
        fixture = cast(c.Record, SummaryLedgerTypeTests().fixture())
        ledger = c.mapping(c.mapping(c.sequence(fixture["cases"])[1])["observation"])[
            "ledger_metadata"
        ]
        result: c.Record = {"exit": 0, "ledger_metadata": ledger, "actual_exit": []}
        response_number = 0
        for row in (item for item in c.C5_COMMANDS if item.case_id == case):
            outcome = c.c5_expected_exit(row)
            c.sequence(result["actual_exit"]).append(outcome)
            admissions.append(
                {
                    "case_id": case,
                    "checkpoint_id": row.checkpoint,
                    "actual_exit": outcome,
                }
            )
            window = c.C5_WINDOWS.get(row.checkpoint, ())
            counts = c.counters(
                row.checkpoint
                not in (
                    case + "_B_version",
                    case + "_B_fmt",
                    case + "_B_init",
                )
            )
            counts.update(
                {
                    "received": len(window),
                    "admitted": len(window),
                    "completed": len(window),
                    "tls_connections": len(window),
                    "effects": sum(
                        step in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                        for step in window
                    ),
                }
            )
            positions = (
                (
                    ("client_create", 1),
                    ("client_read", 1),
                    ("credentials_select", 1),
                    ("credentials_method", 2),
                    ("credentials_secret", 3),
                    ("credentials_read", 3),
                )
                if row.stage == "B"
                else (("client_read", 3), ("credentials_read", 3))
                if row.command == "plan"
                else (
                    ("credentials_select", 3),
                    ("credentials_secret", 4),
                    ("credentials_read", 4),
                )
            )
            responses: list[c.JSON] = []
            for ordinal, step in enumerate(window, 1):
                response_number += 1
                owner, revision = positions[ordinal - 1]
                variant = "not_applicable" if step == "SELECT" else c.C5_VARIANTS[case]
                responses.append(
                    {
                        "checkpoint_id": row.checkpoint,
                        "ordinal": ordinal,
                        "owner": owner,
                        "request_ref": "request-" + str(response_number),
                        "response_path": case
                        + "/inputs/response-"
                        + str(response_number)
                        + ".http",
                        "response_sha256": "2" * 64,
                        "response_bytes": 12,
                        "variant": variant,
                        "field_present": variant not in ("not_applicable", "missing"),
                        "field_type": "absent"
                        if variant in ("not_applicable", "missing")
                        else "null"
                        if variant == "null"
                        else "string",
                        "value_channel": (
                            "G" if revision < 3 else "V1" if revision == 3 else "V2"
                        )
                        if variant == "nonempty"
                        else None,
                        "service_revision": revision,
                    }
                )
            checkpoints[row.checkpoint] = {
                "validity": "valid",
                "sealed": True,
                "omission": "pass",
                "operation_result": "pass",
                "counts": counts,
                "response_observations": responses,
            }
        return result, checkpoints, admissions

    def test_projector_complete_four_cases_and_counted_once(self) -> None:
        import contract as c
        import run_proof as runner

        for case in c.C5_CASES:
            result, checkpoints, admissions = self.case_evidence(case)
            value = runner.c5_case_result(
                case,
                cast(c.Record, result),
                cast(dict[str, c.Record], checkpoints),
                cast(list[c.JSON], admissions),
                namespace_started=True,
                verified=True,
            )
            self.assertEqual(value["completion_state"], "complete")
            self.assertEqual(len(c.sequence(value["response_observations"])), 15)
            self.assertEqual(c.mapping(value["request_counts"])["received"], 15)
            self.assertEqual(c.mapping(value["request_counts"])["effects"], 4)
            self.assertEqual(
                [
                    (
                        c.mapping(c.mapping(item)["request_counts"])["received"],
                        c.mapping(c.mapping(item)["request_counts"])["effects"],
                    )
                    for item in c.sequence(value["stages"])
                ],
                [(6, 3), (2, 0), (2, 0), (5, 1)],
            )
            self.assertEqual(c.mapping(value["request_counts"])["attempted"], None)

    def test_projector_incomplete_observation_preserves_executed_stages(self) -> None:
        import contract as c
        import run_proof as runner

        result, checkpoints, admissions = self.case_evidence("C5C")
        value = runner.c5_case_result(
            "C5C",
            cast(c.Record, result),
            cast(dict[str, c.Record], checkpoints),
            cast(list[c.JSON], admissions),
            namespace_started=True,
            verified=False,
        )
        self.assertEqual(value["validity"], "invalid")
        self.assertEqual(value["completion_state"], "stopped")
        self.assertEqual(value["actual_exit"], value["expected_exit"])
        self.assertEqual(
            [
                c.mapping(item)["completion_state"]
                for item in c.sequence(value["stages"])
            ],
            ["stopped"] * 4,
        )
        self.assertIsNone(c.mapping(value["request_counts"])["received"])
        self.assertIsNone(value["observation"])
        self.assertIn(
            {
                "field": "received",
                "scope": "C5C",
                "reason": "required_evidence_unavailable",
            },
            c.sequence(value["uncertainty"]),
        )

    def test_projector_negative_prefix_and_unstarted_suffix(self) -> None:
        import contract as c
        import run_proof as runner

        result_raw, checkpoints_raw, admissions_raw = self.case_evidence("C5M")
        result = cast(c.Record, result_raw)
        checkpoints = cast(dict[str, c.Record], checkpoints_raw)
        admissions = cast(list[c.JSON], admissions_raw)
        stop = "C5M_N_plan"
        rows = [row for row in c.C5_COMMANDS if row.case_id == "C5M"]
        offset = next(i for i, row in enumerate(rows) if row.checkpoint == stop)
        checkpoints = dict(list(checkpoints.items())[: offset + 2])
        admissions = admissions[: offset + 1]
        actual: c.Record = {
            "command_id": stop,
            "exit": 1,
            "signal": None,
            "not_started": False,
        }
        c.mapping(admissions[-1])["actual_exit"] = actual
        result["actual_exit"] = [
            c.c5_expected_exit(row)
            if i < offset
            else actual
            if i == offset
            else c.c5_expected_exit(row, not_started=True)
            for i, row in enumerate(rows)
        ]
        result["exit"] = 1
        checkpoints[stop].update({"operation_result": "fail", "omission": "blocked"})
        value = runner.c5_case_result(
            "C5M",
            result,
            checkpoints,
            admissions,
            namespace_started=True,
            verified=True,
        )
        self.assertEqual(
            (value["validity"], value["operation_result"]), ("valid", "fail")
        )
        self.assertEqual(
            [
                c.mapping(item)["completion_state"]
                for item in c.sequence(value["stages"])
            ],
            ["complete", "stopped", "not_started", "not_started"],
        )
        self.assertEqual(c.mapping(value["request_counts"])["received"], 8)
        self.assertEqual(c.mapping(value["request_counts"])["effects"], 3)
        self.assertEqual(c.mapping(c.sequence(value["actual_exit"])[offset])["exit"], 1)
        empty = runner.c5_case_result(
            "C5E",
            None,
            {},
            [],
            namespace_started=False,
            verified=False,
        )
        self.assertEqual(empty["completion_state"], "not_started")
        self.assertTrue(
            all(item == 0 for item in c.mapping(empty["request_counts"]).values())
        )

    def metadata_evidence(
        self, manifest_hashes: object
    ) -> tuple[object, dict[str, tuple[int, int]]]:
        import contract as c

        manifests = cast(c.Record, manifest_hashes)
        record: c.Record = {
            "logical_class": "ordinary_output",
            "expected": True,
            "exists": True,
            "bytes": 7,
            "sha256": "3" * 64,
            "format": "text",
            "check": "clear",
            "completeness": "complete",
        }
        artifacts: list[c.JSON] = [dict(record) for _ in range(1532)]
        ranges: dict[str, tuple[int, int]] = {}
        copies, remainder = divmod(7133, len(manifests)) if manifests else (0, 0)
        for index, (checkpoint, digest) in enumerate(manifests.items()):
            start = len(artifacts)
            artifacts.extend(dict(record) for _ in range(copies + (index < remainder)))
            stop = len(artifacts)
            artifacts.extend(
                (
                    {**record, "format": "JSON", "sha256": digest},
                    {**record, "format": "JSON", "sha256": "4" * 64},
                )
            )
            ranges[checkpoint] = (start, stop)
        return artifacts, ranges

    def test_full_scale_metadata_uses_bound_manifests_without_physical_dedup(
        self,
    ) -> None:
        import contract as c
        import run_proof as runner

        manifests: c.Record = {
            checkpoint: c.sha256(checkpoint.encode("ascii"))
            for checkpoint in c.C5_SUITE_CONTRACT.checkpoint_ids
        }
        raw_artifacts, ranges = self.metadata_evidence(manifests)
        artifacts = cast(list[c.JSON], raw_artifacts)
        self.assertEqual(len(artifacts), 8943)
        self.assertEqual(sum(stop - start for start, stop in ranges.values()), 7133)
        before = c.encode(artifacts)
        with self.assertRaisesRegex(c.Invalid, "json_limit"):
            c.strict_json(before)
        projected = runner.c5_artifact_metadata(artifacts, ranges, manifests)
        self.assertEqual(len(projected), 1810)
        self.assertEqual(c.strict_json(c.encode(projected)), projected)
        self.assertEqual(c.encode(artifacts), before)
        self.assertEqual(
            sum(c.integer(c.mapping(row)["bytes"]) for row in artifacts), 8943 * 7
        )
        references = {
            c.string(c.mapping(row)["logical_class"]): c.mapping(row)["sha256"]
            for row in projected
            if c.string(c.mapping(row)["logical_class"]).endswith("_manifest")
        }
        self.assertEqual(
            references, {key + "_manifest": value for key, value in manifests.items()}
        )

        start, _ = ranges["LC0"]
        for offset in (0, 1):
            c.mapping(artifacts[start + offset])["check"] = "match"
        c.mapping(artifacts[start + 2])["completeness"] = "incomplete"
        negative = runner.c5_artifact_metadata(artifacts, ranges, manifests)
        self.assertEqual(len(negative), 1813)
        self.assertEqual(sum(c.mapping(row)["check"] == "match" for row in negative), 2)
        self.assertEqual(
            sum(c.mapping(row)["completeness"] == "incomplete" for row in negative), 1
        )
        self.assertEqual(len(artifacts), 8943)
        self.assertEqual(c.strict_json(c.encode(negative)), negative)

    def test_metadata_projection_rejects_wrong_ranges_and_manifest_bindings(
        self,
    ) -> None:
        import contract as c
        import run_proof as runner

        manifests: c.Record = {"LC0": "1" * 64}
        raw_artifacts, ranges = self.metadata_evidence(manifests)
        artifacts = cast(list[c.JSON], raw_artifacts)
        start, stop = ranges["LC0"]
        for wrong in (
            {"LC0": (-1, stop)},
            {"LC0": (stop + 1, stop)},
            {"LC0": (start, len(artifacts))},
            {"LC1_version": (start, stop)},
            {"LC0": (start, stop - 1)},
        ):
            with self.subTest(ranges=wrong), self.assertRaises(c.Invalid):
                runner.c5_artifact_metadata(artifacts, wrong, manifests)
        for wrong_hashes in ({}, {"LC0": "2" * 64}):
            with self.subTest(hashes=wrong_hashes), self.assertRaises(c.Invalid):
                runner.c5_artifact_metadata(
                    artifacts, ranges, cast(c.Record, wrong_hashes)
                )
        for defect in ({"exists": False}, {"format": "text"}):
            changed = list(artifacts)
            changed[stop] = {**c.mapping(changed[stop]), **defect}
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                runner.c5_artifact_metadata(changed, ranges, manifests)

    def test_full_scale_main_success_and_failure_record_round_trips(self) -> None:
        import contract as c

        for mode, expected in (
            ("success", 0),
            ("canonical_failure", 2),
            ("final_record", 2),
            ("final_hash", 2),
            ("operation", 1),
        ):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                code, _, _ = self.exercise_main(mode, Path(folder), full_metadata=True)
                self.assertEqual(code, expected)
                path = Path(folder) / "unit-evidence/summary.json"
                if mode == "final_record":
                    self.assertFalse(path.exists())
                else:
                    summary = c.validate_summary(
                        c.strict_json(path.read_bytes()), c.C5_SUITE_CONTRACT
                    )
                    self.assertLessEqual(
                        len(c.sequence(summary["artifact_metadata"])), 1810
                    )

    def exercise_main(
        self, mode: str, root: Path, *, full_metadata: bool = False
    ) -> tuple[int, object, list[str]]:
        import time
        from contextlib import redirect_stdout
        from io import StringIO
        from types import FrameType
        from typing import Any
        from unittest.mock import patch

        import contract as c
        import isolation
        import run_proof as runner

        suite = c.C5_SUITE_CONTRACT
        evidence = root / "unit-evidence"
        hashes: c.Record = {name: "1" * 64 for name in c.C5_SOURCES}
        basis = cast(c.Record, C5ResultTests().run_record())
        compatibility = cast(c.Record, LifecycleSchemaTests().summary())
        compatibility_cases = {
            c.string(c.mapping(item)["id"]): c.mapping(item)
            for item in c.sequence(compatibility["cases"])
        }
        budget = MagicMock()
        counts: c.Record = {field: 0 for field in c.BUDGET_FIELDS}
        current: c.Record = {
            "status": "in_flight",
            "reserved": dict(suite.limits),
            "observed": counts,
            "conservative_consumption": dict(suite.limits),
            "unknown_totals": list(c.BUDGET_FIELDS),
            "final_evidence": None,
            "checkpoint_admissions": [],
        }
        budget.counts = counts
        budget.current = current
        budget.status_projection.side_effect = lambda: {
            key: c.strict_json(c.encode(current[key]))
            for key in (
                "status",
                "reserved",
                "observed",
                "conservative_consumption",
                "unknown_totals",
                "final_evidence",
            )
        }
        state: dict[str, object] = {}
        names: list[str] = []
        published: dict[str, bytes] = {}
        normal_write = isolation.write_private

        def write(path: Path, data: bytes) -> None:
            if path.name == "summary.json" and mode == "final_record":
                raise OSError("unit_summary_publication")
            normal_write(path, data)
            if path.name in ("run.json", "summary.json"):
                self.assertNotIn(path.name, published)
                published[path.name] = data

        def reserve(run: str, target: Path, sources: c.Record, bundle: Path) -> None:
            self.assertFalse(target.exists())
            self.assertEqual(target, evidence)
            self.assertEqual(sources, hashes)
            current["run"] = run
            current["evidence_root"] = str(target)

        budget.reserve.side_effect = reserve

        def complete(observed: c.Record) -> None:
            self.assertEqual(observed, counts)
            run = c.validate_run(
                c.strict_json((evidence / "run.json").read_bytes()), suite
            )
            summary = c.validate_summary(
                c.strict_json((evidence / "summary.json").read_bytes()), suite
            )
            terminal = c.validate_c5_terminal(
                c.strict_json((evidence / "terminal.json").read_bytes())
            )
            self.assertEqual((observed["received"], observed["effects"]), (85, 23))
            self.assertEqual(c.mapping(summary["grant_status"])["status"], "in_flight")
            self.assertEqual(c.mapping(summary["grant_status"])["final_evidence"], None)
            self.assertEqual(run["terminal_ref"], "terminal.json")
            self.assertEqual(terminal["run_sha256"], c.sha256(published["run.json"]))
            self.assertEqual(
                terminal["summary_sha256"], c.sha256(published["summary.json"])
            )
            self.assertEqual(len(c.sequence(terminal["completed_checkpoints"])), 139)
            self.assertEqual(len(c.sequence(terminal["termination_refs"])), 14)
            self.assertEqual(terminal["unstarted_commands"], [])
            if mode == "final_hash":
                raise c.Invalid("unit_final_hash_loss")
            current.update(
                {
                    "status": "verified_complete",
                    "reserved": {field: 0 for field in c.BUDGET_FIELDS},
                    "unknown_totals": [],
                    "final_evidence": {
                        name: c.sha256((evidence / name).read_bytes())
                        for name in ("run.json", "summary.json", "terminal.json")
                    },
                }
            )

        budget.complete.side_effect = complete

        def quarantine(*, counts_complete: bool = False) -> None:
            if mode == "quarantine":
                raise OSError("unit_quarantine_persistence")
            current["status"] = "quarantined"
            if counts_complete:
                current["unknown_totals"] = []

        budget.quarantine.side_effect = quarantine

        def create(
            name: str,
            case_id: str,
            mode: str = "case",
            peer_port: int | None = None,
            fault: str | None = None,
        ) -> MagicMock:
            names.append(name)
            cast(list[str], state["created_names"]).append(name)
            frame = cast(FrameType, state["frame"])
            frame.f_locals["stopped_at"] = case_id
            instance = MagicMock()
            instance.evidence = evidence / name
            instance.configuration = {"case_id": case_id, "mode": mode, "fault": fault}
            instance.evidence.mkdir(mode=0o700)
            (instance.evidence / "inputs").mkdir(mode=0o700)
            write(
                instance.evidence / "inputs/endpoint.json", c.encode(basis["endpoint"])
            )
            if name == "Q0-peer":
                write(instance.evidence / "inputs/peer.json", c.encode({"port": 12345}))
            instance.terminate.return_value = {
                "all_owned_dead": True,
                "reap_complete": True,
                "namespace_identified": True,
                "descendant_exits": [{"signal": 9}],
            }
            cast(list[object], state["owned"]).append(instance)
            return instance

        def drive(
            instance: MagicMock,
            *,
            pause_peer: bool = False,
            expected_fault: bool = False,
        ) -> c.Record:
            if mode == "initial":
                raise c.Invalid("unit_initial_endpoint_unavailable")
            if pause_peer:
                return {"paused": True}
            case = c.string(instance.configuration["case_id"])
            name = instance.evidence.name
            if mode in ("compatibility", "quarantine") and case == "Q1":
                raise c.Invalid("unit_compatibility_observation_loss")
            checkpoints = cast(dict[str, c.Record], state["checkpoint_records"])
            manifests = cast(c.Record, state["checkpoint_hashes"])
            admissions = c.sequence(current["checkpoint_admissions"])
            negative = case == "C5M" and mode in ("c5_prefix", "operation")
            result: c.Record
            new_checkpoints: dict[str, c.Record] = {}
            if case in c.C5_CASES:
                raw_result, raw_checkpoints, raw_admissions = self.case_evidence(case)
                result = cast(c.Record, raw_result)
                new_checkpoints = cast(dict[str, c.Record], raw_checkpoints)
                new_admissions = cast(list[c.JSON], raw_admissions)
                if negative:
                    stop = case + ("_B_apply" if mode == "c5_prefix" else "_N_plan")
                    rows = [row for row in c.C5_COMMANDS if row.case_id == case]
                    offset = next(
                        i for i, row in enumerate(rows) if row.checkpoint == stop
                    )
                    new_checkpoints = dict(list(new_checkpoints.items())[: offset + 2])
                    new_admissions = new_admissions[: offset + 1]
                    actual: c.Record = {
                        "command_id": stop,
                        "exit": 1,
                        "signal": None,
                        "not_started": False,
                    }
                    c.mapping(new_admissions[-1])["actual_exit"] = actual
                    result["actual_exit"] = [
                        c.c5_expected_exit(row)
                        if i < offset
                        else actual
                        if i == offset
                        else c.c5_expected_exit(row, not_started=True)
                        for i, row in enumerate(rows)
                    ]
                    new_checkpoints[stop].update(
                        {"operation_result": "fail", "omission": "blocked"}
                    )
                    result["exit"] = 1
                    cast(FrameType, state["frame"]).f_locals["stopped_at"] = stop
                admissions.extend(new_admissions)
                result["counts"] = c.counters(True)
                for field in c.COUNTERS:
                    if field not in c.CLIENT_COUNTERS:
                        c.mapping(result["counts"])[field] = sum(
                            c.integer(c.mapping(item["counts"])[field])
                            for item in new_checkpoints.values()
                        )
                result["provider_ran"] = True
            else:
                record = compatibility_cases[case]
                result = {
                    "counts": record["request_counts"],
                    "expected_exit": record["expected_exit"],
                    "actual_exit": record["actual_exit"],
                    "provider_ran": case in ("Q1", "Q2", "LC"),
                    "findings": record["safe_findings"],
                    "exit": 2 if expected_fault else 0,
                    "ledger_metadata": c.mapping(record["observation"])[
                        "ledger_metadata"
                    ],
                }
                if case == "LC":
                    new_checkpoints["LC0"] = {
                        "counts": c.counters(False),
                        "commands": [],
                    }
                    for stage_raw in c.sequence(compatibility["lifecycle_checkpoints"]):
                        stage = c.mapping(stage_raw)
                        for i, outcome in enumerate(c.sequence(stage["actual_exit"])):
                            identity = c.string(c.mapping(outcome)["command_id"])
                            values = (
                                stage["request_counts"] if i == 0 else c.counters(True)
                            )
                            new_checkpoints[identity] = {
                                "counts": values,
                                "commands": [{"expected": outcome, "actual": outcome}],
                            }
                            admissions.append(
                                {
                                    "case_id": "LC",
                                    "checkpoint_id": identity,
                                    "actual_exit": outcome,
                                }
                            )
                elif case in ("Q1", "Q2"):
                    admissions.extend(
                        {
                            "case_id": case,
                            "command_id": command,
                            "checkpoint_id": case + "_" + command,
                            "actual_exit": {
                                "command_id": case + "_" + command,
                                "exit": 2
                                if command == "plan"
                                else 1
                                if case == "Q2" and command == "apply"
                                else 0,
                                "signal": None,
                                "not_started": False,
                            },
                        }
                        for command in c.COMMAND_IDS
                    )
                elif name == "Q0":
                    admissions.append(
                        {
                            "case_id": "Q0",
                            "checkpoint_id": "Q0_probe",
                            "actual_exit": {
                                "command_id": "Q0_probe",
                                "exit": 0,
                                "signal": None,
                                "not_started": False,
                            },
                        }
                    )
            result.update(
                {
                    "case_id": case,
                    "isolation": c.sequence(basis["isolation_check_results"])[0],
                    "required_artifacts": [],
                }
            )
            checkpoints.update(new_checkpoints)
            manifests.update(
                {
                    key: c.sha256(c.encode(value))
                    for key, value in new_checkpoints.items()
                }
            )
            for field in c.BUDGET_FIELDS:
                amount = (
                    0
                    if field == "plugin_connections"
                    else c.integer(c.mapping(result["counts"])[field])
                )
                counts[field] = c.integer(counts[field]) + amount
            cast(c.Record, state["reconciled_counts"]).update(counts)
            cast(list[object], state["owned"]).remove(instance)
            write(
                instance.evidence / "outer-lifetime.json",
                c.encode(instance.terminate()),
            )
            cast(dict[str, c.Record], state["results"])[case] = result
            if case == "C5M" and mode == "incomplete":
                raise c.Invalid("unit_final_observation_loss")
            cast(set[str], state["verified_names"]).add(name)
            if negative:
                raise c.Failure("c5_operation_mismatch")
            return result

        canonical_calls = 0

        def canonical(*, stopped: bool = False) -> None:
            nonlocal canonical_calls
            canonical_calls += 1
            self.assertEqual(cast(list[object], state["owned"]), [])
            cast(FrameType, state["frame"]).f_locals["final_scan_started"] = (
                time.monotonic() - (121 if mode == "deadline" else 0)
            )
            if full_metadata:
                raw_artifacts, ranges = self.metadata_evidence(
                    state["checkpoint_hashes"]
                )
                artifacts = cast(list[c.JSON], state["all_artifacts"])
                artifacts.extend(cast(list[c.JSON], raw_artifacts))
                cast(dict[str, tuple[int, int]], state["snapshot_ranges"]).update(
                    ranges
                )
                # The flattened scale must fail. The real main projector,
                # writer, Scanner and strict JSON readback execute below.
                with self.assertRaisesRegex(c.Invalid, "json_limit"):
                    c.strict_json(c.encode(artifacts))
                self.assertEqual(
                    sum(c.integer(c.mapping(row)["bytes"]) for row in artifacts),
                    7 * len(artifacts),
                )
            if mode == "canonical_failure":
                raise c.Invalid("unit_canonical_original_missing")
            cast(FrameType, state["frame"]).f_locals["canonical_complete"] = True

        def install(frame: FrameType, event: str, arg: object) -> Any:
            # Python 3.13's write-through frame locals replace only native I/O
            # boundaries in this isolated unit run. Production has no test hook,
            # alternate CLI, provider/listener or real grant. The actual main
            # sequence, record validators, writers and failure finalizer execute.
            if (
                frame.f_code is runner.main.__code__
                and event == "line"
                and not state
                and "finalize_c5_failure" in frame.f_locals
            ):
                state.update(frame.f_locals)
                state["frame"] = frame
                frame.f_locals["create_case"] = create
                frame.f_locals["drive"] = drive
                frame.f_locals["final_lifecycle_scans"] = canonical
            return install

        self.assertIsNone(sys.gettrace())
        with (
            patch.object(c, "check_environment"),
            patch.object(
                c, "validate_bundle", return_value=({}, c.QUALIFIED_BUNDLE_HASH)
            ),
            patch.object(c, "source_inventory", return_value=hashes),
            patch.object(
                c,
                "parse_cli",
                side_effect=[
                    (suite, root / "unit-bundle", evidence),
                    c.Invalid("guard"),
                    c.Invalid("guard"),
                ],
            ),
            patch.object(c, "ledger_path", return_value=root / "unit-budget.json"),
            patch.object(c, "BudgetLedger", return_value=budget),
            patch.object(isolation, "write_private", side_effect=write),
            redirect_stdout(StringIO()),
        ):
            sys.settrace(install)
            try:
                code = runner.main()
            finally:
                sys.settrace(None)
        budget.reserve.assert_called_once()
        budget.close.assert_called_once()
        self.assertEqual(canonical_calls, 1)
        for name, original in published.items():
            self.assertEqual((evidence / name).read_bytes(), original)
        if mode == "success":
            budget.complete.assert_called_once()
            budget.quarantine.assert_not_called()
            self.assertEqual(current["status"], "verified_complete")
        else:
            if mode == "final_hash":
                budget.complete.assert_called_once()
                self.assertTrue((evidence / "terminal-before-failure.json").is_file())
            else:
                budget.complete.assert_not_called()
            budget.quarantine.assert_called_once()
            self.assertEqual(current["reserved"], suite.limits)
            self.assertIsNone(current["final_evidence"])
            self.assertEqual(
                current["status"],
                "in_flight" if mode == "quarantine" else "quarantined",
            )
            failure = c.mapping(c.strict_json((evidence / "failure.json").read_bytes()))
            self.assertEqual(failure["quarantine_persisted"], mode != "quarantine")
            if mode == "canonical_failure":
                self.assertEqual(
                    failure["primary_safe_code"], "unit_canonical_original_missing"
                )
            if mode == "deadline":
                self.assertEqual(
                    failure["primary_safe_code"],
                    "c5_canonical_and_terminal_deadline",
                )
                self.assertGreaterEqual(
                    c.integer(failure["finalization_elapsed_ms"]), 121000
                )
        terminal = c.validate_c5_terminal(
            c.strict_json((evidence / "terminal.json").read_bytes())
        )
        self.assertEqual(
            terminal["status"],
            "valid_pass"
            if mode == "success"
            else "valid_fail"
            if mode in ("c5_prefix", "operation")
            else "invalid",
        )
        return code, terminal, names

    def test_full_main_sequence_and_finalization_with_native_doubles(self) -> None:
        import contract as c

        for mode in (
            "success",
            "compatibility",
            "c5_prefix",
            "operation",
            "incomplete",
            "final_record",
            "final_hash",
            "quarantine",
            "deadline",
            "canonical_failure",
        ):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                code, raw_terminal, names = self.exercise_main(mode, Path(folder))
                terminal = cast(c.Record, raw_terminal)
                self.assertEqual(
                    code,
                    0
                    if mode == "success"
                    else 1
                    if mode in ("c5_prefix", "operation")
                    else 2,
                )
                expected_names = list(c.C5_TERMINATION_CASES)
                if mode in ("compatibility", "quarantine"):
                    expected_names = expected_names[:9]
                    self.assertIsNone(c.mapping(terminal["counts"])["received"])
                elif mode in ("c5_prefix", "operation", "incomplete"):
                    expected_names = expected_names[:12]
                    self.assertTrue(
                        all(
                            row.checkpoint in c.sequence(terminal["unstarted_commands"])
                            for row in c.C5_COMMANDS
                            if row.case_id in ("C5N", "C5E")
                        )
                    )
                self.assertEqual(names, expected_names)

    def test_initial_failure_retains_summary_without_inventing_run_endpoint(
        self,
    ) -> None:
        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            code, raw_terminal, names = self.exercise_main("initial", root)
            terminal = cast(c.Record, raw_terminal)
            self.assertEqual(code, 2)
            self.assertEqual(names, ["Q0-peer"])
            self.assertIsNone(terminal["run_sha256"])
            self.assertFalse((root / "unit-evidence/run.json").exists())
            raw = (root / "unit-evidence/summary.json").read_bytes()
            summary = c.validate_summary(c.strict_json(raw), c.C5_SUITE_CONTRACT)
            self.assertEqual(summary["completion_state"], "stopped")
            self.assertEqual(terminal["summary_sha256"], c.sha256(raw))
            self.assertEqual(terminal["unstarted_commands"], list(c.C5_ALL_COMMAND_IDS))
            self.assertEqual(terminal["unknown_fields"], list(c.BUDGET_FIELDS))


if __name__ == "__main__":
    unittest.main()
