"""Complete contract, admission, event and fixed API unit tests using doubles."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import Any

    import contract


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
        with self.assertRaisesRegex(c.Invalid, "^native_provider_archived$"):
            c.check_environment({})

    def test_archived_provider_stops_parent_and_worker_before_dispatch(self) -> None:
        from unittest.mock import patch

        import contract as c
        import run_proof
        import worker

        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(c, "parse_cli", side_effect=AssertionError("opened bundle")),
            patch.object(os, "execve", side_effect=AssertionError("started provider")),
        ):
            with self.assertRaisesRegex(c.Invalid, "^native_provider_archived$"):
                run_proof.main()
            with self.assertRaisesRegex(c.Invalid, "^native_provider_archived$"):
                worker.run_engine({})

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
    def test_tracer_diagnostic_paths_are_command_bound_and_supervisor_owned(
        self,
    ) -> None:
        import contract as c
        from isolation import input_role

        commands = [
            ("LC", "checkpoints/" + item.checkpoint + "/", item.command)
            for item in c.LIFECYCLE_COMMANDS
        ]
        commands.extend(
            ("C5C", "checkpoints/" + item.checkpoint + "/", item.command)
            for item in c.C5_COMMANDS
            if item.case_id == "C5C"
        )
        commands.extend(
            (item.case_id, "checkpoints/" + item.checkpoint + "/", item.command)
            for item in c.B2U_COMMANDS
        )
        commands.extend(
            (item.case_id, "checkpoints/" + item.checkpoint + "/", item.command)
            for item in c.B2_COMMANDS
        )
        commands.extend(
            (case, "", command) for case in ("Q1", "Q2") for command in c.COMMAND_IDS
        )
        commands.append(("Q0", "", "probe"))
        for case, prefix, command in commands:
            for suffix in ("-fault.json", "-descriptor-fault.json", "-abi.json"):
                name = prefix + command + "-ipc-lifetime" + suffix
                with self.subTest(case=case, name=name):
                    self.assertEqual(input_role(name, case), ("supervisor", "helper"))
            for wrong in (
                command + "-process-fault.json",
                command + "-ipc-lifetime-secret.json",
                "other-ipc-lifetime-fault.json",
                command + "-ipc-lifetime-fault.json/extra",
            ):
                with self.subTest(case=case, wrong=wrong), self.assertRaises(c.Invalid):
                    input_role(prefix + wrong, case)

    def test_tracer_fault_preserves_primary_code_and_supervisor_custody(self) -> None:
        import ctypes
        import time
        from unittest.mock import patch

        import contract as c
        import isolation as iso

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tracer = iso.PluginTracer(
                10,
                cast(iso.Journal, MagicMock()),
                1234,
                time.monotonic() + 30,
                root / "apply-ipc-lifetime.json",
            )

            def failure(*args: object) -> int:
                ctypes.set_errno(5)
                return -1

            with (
                patch.object(tracer.libc, "ptrace", side_effect=failure),
                patch("isolation.write_private", wraps=iso.write_private) as writer,
                self.assertRaisesRegex(
                    c.Invalid, "^owned_ptrace_failure_request_24_errno_5$"
                ),
            ):
                tracer.ptrace(24, 10)
            self.assertEqual(writer.call_args.kwargs, {"producer": "supervisor"})
            fault = c.mapping(
                c.strict_json((root / "apply-ipc-lifetime-fault.json").read_bytes())
            )
            self.assertEqual((fault["request"], fault["errno"]), (24, 5))
            with (
                patch("isolation.write_private", wraps=iso.write_private) as writer,
                self.assertRaisesRegex(c.Invalid, "^unobserved_socket_descriptor$"),
            ):
                tracer.syscall_entry(10, 42, (7, 1, 16))
            self.assertEqual(writer.call_args.kwargs, {"producer": "supervisor"})
            self.assertTrue(
                (root / "apply-ipc-lifetime-descriptor-fault.json").is_file()
            )

    def test_superseded_syscall_exit_stop_requires_resume_and_terminal_wait(
        self,
    ) -> None:
        import ctypes
        import signal
        import time
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer, TraceExitPending

        # PTRACE_EVENT_EXIT remains a ptrace stop, not a terminal wait status.
        # Kernel doubles require its resumption before exposing the real exit.
        def run_mode(mode: str) -> None:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "trace.json"
                tracer = PluginTracer(
                    10, cast(Journal, MagicMock()), 1234, time.monotonic() + 30, path
                )
                if mode != "missing_cause":
                    tracer.group_exits[10] = 0
                if mode == "socket_pending":
                    tracer.tasks[10].pending = (41, (2, 1, 0))
                syscall_observed = False
                resumed = False
                wait_count = 0

                def ptrace(
                    request: int, pid: int, address: int = 0, data: int = 0
                ) -> int:
                    nonlocal syscall_observed, resumed
                    self.assertEqual(pid, 10)
                    if request == 0x420E:
                        payload = bytearray(24)
                        payload[4:8] = (0xC000003E).to_bytes(4, "little")
                        ctypes.memmove(data, bytes(payload), len(payload))
                        syscall_observed = True
                        return 24
                    if request == 24 and syscall_observed:
                        self.assertEqual(tracer.tasks[10].state, "stopped")
                        resumed = True
                        if mode == "resume_race":
                            self.assertTrue(tracer.await_group_exit(pid, request))
                            raise TraceExitPending
                    return 0

                def waitpid(_pid: int, _options: int) -> tuple[int, int]:
                    nonlocal wait_count
                    wait_count += 1
                    if wait_count == 1:
                        return 10, signal.SIGSTOP << 8 | 0x7F
                    if wait_count == 2:
                        return 10, (signal.SIGTRAP | 0x80) << 8 | 0x7F
                    self.assertTrue(resumed, "exit stop was never resumed")
                    self.assertEqual(wait_count, 3)
                    return 10, 3 << 8

                with (
                    patch.object(os, "waitpid", side_effect=waitpid),
                    patch.object(tracer, "ptrace", side_effect=ptrace),
                    patch.object(
                        tracer, "safe_process_status", return_value={"Tgid": "10"}
                    ),
                    patch.object(
                        tracer,
                        "stopped_kernel_metadata",
                        return_value={
                            "signal": {
                                "returned": 0,
                                "signal_code": signal.SIGTRAP | (6 << 8),
                            }
                        },
                    ),
                ):
                    if mode in ("missing_cause", "socket_pending"):
                        with self.assertRaises(c.Invalid):
                            tracer.run()
                        self.assertFalse(resumed)
                        self.assertFalse(path.exists())
                    else:
                        actual, record = tracer.run()
                        self.assertEqual(actual, 3)
                        self.assertEqual(wait_count, 3)
                        self.assertIs(record["all_tracees_reaped"], True)
                        self.assertEqual(
                            record["exits"],
                            [{"process_ref": "process-10", "exit": 3, "signal": None}],
                        )
                        self.assertEqual(c.strict_json(path.read_bytes()), record)
                        self.assertEqual(tracer.tasks, {})

        for mode in ("resume", "resume_race", "missing_cause", "socket_pending"):
            with self.subTest(mode=mode):
                run_mode(mode)

    def test_valid_wait_status_fixture_preserves_actual_root_exit(self) -> None:
        import signal
        import time
        from unittest.mock import call, patch

        import contract as c
        from isolation import Journal, PluginTracer

        # Linux waitpid(2): stopped status is signal << 8 | 0x7f; exit is code << 8.
        # Only os.waitpid/ptrace/proc metadata are doubles; the tracer loop and
        # closed evidence write/readback run normally. No native child is launched.
        with tempfile.TemporaryDirectory() as folder:
            trace_path = Path(folder) / "trace.json"
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, time.monotonic() + 30, trace_path
            )
            with (
                patch.object(
                    os,
                    "waitpid",
                    side_effect=[(10, signal.SIGSTOP << 8 | 0x7F), (10, 3 << 8)],
                ) as waits,
                patch.object(tracer, "ptrace", return_value=0),
                patch.object(
                    tracer, "safe_process_status", return_value={"Tgid": "10"}
                ),
            ):
                actual_exit, record = tracer.run()
            self.assertEqual(actual_exit, 3)
            self.assertEqual(c.strict_json(trace_path.read_bytes()), record)
            self.assertEqual(
                record["exits"],
                [{"process_ref": "process-10", "exit": 3, "signal": None}],
            )
            self.assertIs(record["all_tracees_reaped"], True)
            self.assertEqual(
                waits.call_args_list, [call(10, os.WUNTRACED), call(-1, 0x40000000)]
            )
            self.assertEqual(tracer.tasks, {})

    def test_pending_child_exit_waits_for_positive_parent_event(self) -> None:
        import ctypes
        import signal
        import time
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer

        # WSL kernel linux-msft-wsl-6.18.33.2: kernel_clone wakes the child
        # before ptrace_event_pid; do_exit reports PTRACE_EVENT_EXIT.
        # An exit stop supersedes the pending SIGSTOP, but grants no ownership.
        initial = signal.SIGSTOP << 8 | 0x7F
        exit_stop = 6 << 16 | signal.SIGTRAP << 8 | 0x7F
        clone_stop = 3 << 16 | signal.SIGTRAP << 8 | 0x7F
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.json"
            tracer = PluginTracer(
                10, cast(Journal, MagicMock()), 1234, time.monotonic() + 30, path
            )
            parent_confirmed = False

            def ptrace(request: int, pid: int, address: int = 0, data: int = 0) -> int:
                nonlocal parent_confirmed
                if pid == 20:
                    self.assertTrue(parent_confirmed)
                    self.assertIn(20, tracer.tasks)
                if request == 0x4201:
                    ctypes.c_ulong.from_address(data).value = 20 if pid == 10 else 0
                    if pid == 10:
                        parent_confirmed = True
                return 0

            with (
                patch.object(
                    os,
                    "waitpid",
                    side_effect=[
                        (10, initial),
                        (20, initial),
                        (20, exit_stop),
                        (10, clone_stop),
                        (20, 0),
                        (10, 3 << 8),
                    ],
                ) as waits,
                patch.object(tracer, "ptrace", side_effect=ptrace),
                patch.object(
                    tracer, "safe_process_status", return_value={"Tgid": "10"}
                ),
            ):
                actual_exit, record = tracer.run()
            self.assertEqual(actual_exit, 3)
            self.assertEqual(waits.call_count, 6)
            self.assertEqual(c.strict_json(path.read_bytes()), record)
            self.assertIs(record["all_tracees_reaped"], True)
            self.assertEqual(
                record["kernel_child_ordering"],
                [
                    {"process_ref": "process-20", "state": state}
                    for state in (
                        "awaiting_parent_event",
                        "exit_awaiting_parent_event",
                        "kernel_parent_confirmed",
                    )
                ],
            )
            self.assertEqual(
                record["exits"],
                [
                    {"process_ref": "process-20", "exit": 0, "signal": None},
                    {"process_ref": "process-10", "exit": 3, "signal": None},
                ],
            )
            self.assertEqual(tracer.tasks, {})

    def test_registered_trace_path_preserves_actual_kernel_evidence(
        self,
    ) -> None:
        import signal
        import time
        from unittest.mock import patch

        import contract as c
        import isolation as iso
        from artifact_scan import verify_registry

        # Exercise the source-owned path gate and registry, not only an ordinary
        # temporary file. The only path translation maps the fixed input root.
        for case, checkpoint in (
            ("Q2", None),
            ("LC", "LC2_plan"),
            ("C5C", "C5C_N_plan"),
            ("B2M", "B2M_N_01"),
        ):
            for unknown in (False, True):
                with (
                    self.subTest(case=case, unknown=unknown),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    inputs = Path(folder) / "inputs"
                    inputs.mkdir(mode=0o700)
                    relative_name = (
                        "plan-ipc-lifetime.json"
                        if checkpoint is None
                        else "checkpoints/" + checkpoint + "/plan-ipc-lifetime.json"
                    )
                    trace_path = inputs / relative_name
                    trace_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    original_relative = Path.relative_to
                    original_is_relative = Path.is_relative_to

                    def relative(
                        path: Path,
                        *other: str | os.PathLike[str],
                        walk_up: bool = False,
                        _root: Path = inputs,
                        _relative: Callable[..., Path] = original_relative,
                    ) -> Path:
                        return _relative(
                            path,
                            *(
                                _root if str(item) == "/evidence/inputs" else item
                                for item in other
                            ),
                            walk_up=walk_up,
                        )

                    def is_relative(
                        path: Path,
                        *other: str | os.PathLike[str],
                        _root: Path = inputs,
                        _relative: Callable[..., bool] = original_is_relative,
                    ) -> bool:
                        return _relative(
                            path,
                            *(
                                _root if str(item) == "/evidence/inputs" else item
                                for item in other
                            ),
                        )

                    tracer = iso.PluginTracer(
                        10,
                        cast(iso.Journal, MagicMock()),
                        1234,
                        time.monotonic() + 30,
                        trace_path,
                    )
                    with (
                        patch.object(Path, "relative_to", relative),
                        patch.object(Path, "is_relative_to", is_relative),
                        patch.object(iso, "_INPUT_SUITE", c.B2_SUITE_CONTRACT),
                        patch.object(iso, "_INPUT_CASE", case),
                        patch.object(iso, "_INPUT_CHECKPOINT", checkpoint),
                        patch.object(iso, "_DECLARED_INPUTS", {}),
                        patch.object(iso, "_INPUT_RECORDS", {}),
                        patch.object(
                            os,
                            "waitpid",
                            side_effect=[
                                (10, signal.SIGSTOP << 8 | 0x7F),
                                (77 if unknown else 10, 3 << 8),
                            ],
                        ),
                        patch.object(tracer, "ptrace", return_value=0) as ptrace,
                        patch.object(
                            tracer, "safe_process_status", return_value={"Tgid": "10"}
                        ),
                    ):
                        if checkpoint is not None:
                            iso.remember_input(inputs / "checkpoints")
                            iso.remember_input(trace_path.parent)
                        if unknown:
                            with self.assertRaisesRegex(
                                c.Invalid, "^unowned_trace_event$"
                            ):
                                tracer.run()
                        else:
                            actual_exit, _ = tracer.run()
                            self.assertEqual(actual_exit, 3)
                        raw = trace_path.read_bytes()
                        record = c.mapping(c.strict_json(raw))
                        self.assertIs(record["all_tracees_reaped"], not unknown)
                        if unknown:
                            self.assertEqual(record["process_ref"], "process-77")
                            self.assertEqual(record["wait_status"], 3 << 8)
                            self.assertIsNone(record["root_exit_observed"])
                            self.assertEqual(set(tracer.tasks), {10})
                        else:
                            self.assertEqual(tracer.tasks, {})
                        registry = verify_registry(
                            inputs, iso.declared_registry(), case, b2=True
                        )
                        entries = [
                            c.mapping(item)
                            for item in c.sequence(registry["entries"])
                            if c.mapping(item)["type"] == "file"
                        ]
                        self.assertEqual(len(entries), 1)
                        self.assertEqual(entries[0]["path"], relative_name)
                        self.assertEqual(entries[0]["sha256"], c.sha256(raw))
                        self.assertEqual(entries[0]["producer"], "supervisor")
                        self.assertEqual(entries[0]["checkpoint_id"], checkpoint)
                        self.assertTrue(
                            all(call.args[1] == 10 for call in ptrace.call_args_list)
                        )

    def test_unknown_wait_status_retains_evidence_without_relaxing_ownership(
        self,
    ) -> None:
        import signal
        import time
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer

        initial = signal.SIGSTOP << 8 | 0x7F
        # ptrace(2): an auto-attached child's SIGSTOP can precede its parent's
        # event. Other statuses, duplicate pending stops and the fixed 64 cap
        # still fail; metadata collection must not ptrace an unproven task.
        cases = {
            "terminal": [(20, 7 << 8)],
            "other_stop": [(20, signal.SIGTRAP << 8 | 0x7F)],
            "duplicate": [(20, initial), (20, initial)],
            "capacity": [(pid, initial) for pid in range(20, 85)],
        }
        for name, events in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "trace.json"
                tracer = PluginTracer(
                    10, cast(Journal, MagicMock()), 1234, time.monotonic() + 30, path
                )
                with (
                    patch.object(os, "waitpid", side_effect=[(10, initial), *events]),
                    patch.object(tracer, "ptrace", return_value=0) as ptrace,
                    patch.object(
                        tracer, "safe_process_status", return_value={"Tgid": "10"}
                    ),
                    self.assertRaisesRegex(c.Invalid, "^unowned_trace_event$"),
                ):
                    tracer.run()
                record = c.mapping(c.strict_json(path.read_bytes()))
                self.assertEqual(record["process_ref"], "process-" + str(events[-1][0]))
                self.assertEqual(record["wait_status"], events[-1][1])
                self.assertIs(record["all_tracees_reaped"], False)
                self.assertIsNone(record["root_exit_observed"])
                self.assertEqual(record["pending_count"], len(events) - 1)
                self.assertLessEqual(len(c.sequence(record["pending_stops"])), 64)
                self.assertLessEqual(
                    len(c.sequence(record["kernel_child_ordering"])), 64
                )
                self.assertTrue(
                    all(call.args[1] == 10 for call in ptrace.call_args_list)
                )
                self.assertEqual(set(path.parent.iterdir()), {path})
                self.assertEqual(set(tracer.tasks), {10})

    def test_pending_exit_does_not_prove_ownership_or_reap(self) -> None:
        import signal
        import time
        from unittest.mock import patch

        import contract as c
        from isolation import Journal, PluginTracer

        initial = signal.SIGSTOP << 8 | 0x7F
        exit_stop = 6 << 16 | signal.SIGTRAP << 8 | 0x7F
        for label, events, expected_error in (
            ("no_initial", [(20, exit_stop)], "unowned_trace_event"),
            (
                "repeated_exit",
                [(20, initial), (20, exit_stop), (20, exit_stop)],
                "unowned_trace_event",
            ),
            (
                "terminal_before_parent",
                [(20, initial), (20, exit_stop), (20, 0)],
                "unowned_trace_event",
            ),
            (
                "other_after_exit",
                [(20, initial), (20, exit_stop), (20, initial)],
                "unowned_trace_event",
            ),
            (
                "parent_never_confirms",
                [(20, initial), (20, exit_stop), (10, 0)],
                "trace_lifetime",
            ),
        ):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "trace.json"
                tracer = PluginTracer(
                    10, cast(Journal, MagicMock()), 1234, time.monotonic() + 30, path
                )
                with (
                    patch.object(os, "waitpid", side_effect=[(10, initial), *events]),
                    patch.object(tracer, "ptrace", return_value=0) as ptrace,
                    patch.object(
                        tracer, "safe_process_status", return_value={"Tgid": "10"}
                    ) as metadata,
                    self.assertRaisesRegex(c.Invalid, "^" + expected_error + "$"),
                ):
                    tracer.run()
                self.assertTrue(
                    all(call.args[1] == 10 for call in ptrace.call_args_list)
                )
                self.assertTrue(
                    all(call.args[0] == 10 for call in metadata.call_args_list)
                )
                self.assertNotIn(20, tracer.tasks)
                if path.exists():
                    record = c.mapping(c.strict_json(path.read_bytes()))
                    self.assertIs(record["all_tracees_reaped"], False)
                    self.assertEqual(record["process_ref"], "process-20")

    def test_group_exit_requires_observed_cause_and_terminal_wait(
        self,
    ) -> None:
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
            set(c.SUITE_CONTRACTS),
            {c.SUITE, c.LIFECYCLE_SUITE, c.C5_SUITE, c.B2_SUITE, c.B2U_SUITE},
        )
        self.assertIs(c.SUITE_CONTRACTS[c.SUITE], c.LEGACY_CONTRACT)
        self.assertIs(c.SUITE_CONTRACTS[c.LIFECYCLE_SUITE], c.LIFECYCLE_SUITE_CONTRACT)
        self.assertIs(c.SUITE_CONTRACTS[c.B2U_SUITE], c.B2U_SUITE_CONTRACT)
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


class B2ContractTests(unittest.TestCase):
    def test_fixed_graph_budgets_and_environments(self) -> None:
        import contract as c
        from synthetic_api import b2_configuration
        from worker import b2_environment

        self.assertEqual(len(c.B2_COMMANDS), 110)
        self.assertEqual(len(c.B2_CHECKPOINT_IDS), 115)
        self.assertEqual(len(c.B2_COMPATIBILITY_CHECKPOINTS), 26)
        self.assertEqual(len(c.B2_SUITE_CONTRACT.checkpoint_ids), 176)
        self.assertEqual(sum(len(steps) for steps in c.B2_WINDOWS.values()), 22)
        self.assertEqual(
            sum(steps.count("CREATE") for steps in c.B2_WINDOWS.values()), 5
        )
        self.assertEqual(c.B2_SUITE_CONTRACT.capacity, (174, 208, 70, 16, 62, 0, 1176))
        self.assertEqual(c.B2_CAPS["B2"], (56, 44, 34, 5, 34, 0, 640))
        for case in c.B2_CASES:
            canaries = {
                label: "gmi_" + label + "_" + "a" * 48
                for label in c.b2_channel_roles(case)
            }
            environment = b2_environment(case, 12345, "unit-public-ca", canaries)
            self.assertEqual(len(environment), 14)
            self.assertEqual(
                c.strict_json(environment["TF_VAR_b2_encryption_config"]),
                b2_configuration(case, "unit-public-ca", canaries),
            )
            self.assertNotIn("TF_VAR_login_secret", environment)
            self.assertNotIn("TF_VAR_credential_version", environment)
            for row in (item for item in c.B2_COMMANDS if item.case_id == case):
                self.assertFalse(
                    any(arg.startswith("-parallelism") for arg in row.arguments)
                )
                if row.command == "show_state":
                    self.assertEqual(row.arguments, ("show", "-json"))
                if row.command == "plan":
                    wanted = (
                        2
                        if row.stage == "B"
                        or (row.stage == "R" and case in ("B2M", "B2S", "B2C"))
                        or row.stage == "E"
                        else 0
                    )
                    self.assertEqual(row.expected_exit, wanted)
                cap = c.b2_command_cap(row.checkpoint)
                if row.checkpoint not in c.B2_WINDOWS:
                    self.assertEqual(tuple(cap.values()), (0, 0, 0, 0, 0, 0, 4))
            with self.assertRaises(c.Invalid):
                b2_environment(case, True, "unit-public-ca", canaries)

    def test_b2_packets_and_old_profile_rejections(self) -> None:
        import contract as c

        hashes: c.Record = {name: "0" * 64 for name in c.B2_SOURCES}
        for case in c.B2_CASES:
            packet: c.Record = {
                "case_id": case,
                "run_id": "unit-b2",
                "mode": "case",
                "source_hashes": hashes,
                "peer_port": None,
                "fault": None,
                "command_id": None,
                "suite": c.B2_SUITE,
                "evidence_profile": c.B2_PROFILE,
                "checkpoint_id": None,
                "stage_id": None,
                "b2_selector": c.b2_selector(case),
            }
            self.assertIs(c.packet_suite(packet), c.B2_SUITE_CONTRACT)
            for row in (item for item in c.B2_COMMANDS if item.case_id == case):
                current = {
                    **packet,
                    "mode": "engine",
                    "command_id": row.command,
                    "checkpoint_id": row.checkpoint,
                    "stage_id": row.stage,
                }
                self.assertIs(c.packet_suite(current), c.B2_SUITE_CONTRACT)
                with self.assertRaises(c.Invalid):
                    c.packet_suite({**current, "stage_id": "initial"})
            for old in (
                c.LEGACY_CONTRACT,
                c.LIFECYCLE_SUITE_CONTRACT,
                c.C5_SUITE_CONTRACT,
            ):
                with self.assertRaises(c.Invalid):
                    c.packet_suite(
                        {**packet, "suite": old.suite, "evidence_profile": old.profile}
                    )
            with self.assertRaises(c.Invalid):
                c.packet_suite(
                    {
                        **packet,
                        "source_hashes": {name: hashes[name] for name in c.C5_SOURCES},
                    }
                )
            with self.assertRaises(c.Invalid):
                c.packet_suite({**packet, "variant": "not_applicable"})
        for case in ("Q1", "LC", "C5C"):
            compatibility: c.Record = {
                "case_id": case,
                "run_id": "unit-b2",
                "mode": "case",
                "source_hashes": hashes,
                "peer_port": None,
                "fault": None,
                "command_id": None,
                "suite": c.B2_SUITE,
                "evidence_profile": c.B2_PROFILE,
                "checkpoint_id": None,
                "stage_id": None,
                "variant": "nonempty" if case == "C5C" else "not_applicable",
            }
            self.assertIs(c.packet_suite(compatibility), c.B2_SUITE_CONTRACT)
        with self.assertRaises(c.Invalid):
            c.packet_suite({**compatibility, "case_id": "C5M", "variant": "missing"})

    def test_b2_journal_fixed_classification_and_registry_roles(self) -> None:
        import contract as c
        from isolation import Journal, input_role, reconcile_journal

        with tempfile.TemporaryDirectory() as folder:
            for case in c.B2_CASES:
                journal = Journal(
                    Path(folder) / (case + ".jsonl"),
                    "unit-b2",
                    case,
                    "server",
                    "family",
                    None,
                    None,
                    suite=c.B2_SUITE_CONTRACT,
                )
                journal.ready()
                row = next(
                    item
                    for item in c.B2_COMMANDS
                    if item.case_id == case and item.command == "apply"
                )
                journal.ready(row.command, row.checkpoint)
                prefix = journal.frozen_prefix()
                values = reconcile_journal(
                    journal.path.read_bytes(), c.B2_SUITE_CONTRACT, prefix=True
                )
                self.assertEqual(prefix["produced"], len(values))
                self.assertEqual(
                    values[-1]["b2_classification"],
                    c.b2_selector(case)["classification"],
                )
                for changed in (
                    {**values[-1], "variant": "nonempty"},
                    {**values[-1], "b2_classification": "not_applicable"},
                    {**values[-1], "stage_id": "E"},
                    {**values[-1], "case_id": "Q1"},
                ):
                    with self.assertRaises(c.Invalid):
                        c.validate_event(changed, c.B2_SUITE_CONTRACT)
                journal.seal()
                for certificate in ("server.pem", "ca.pem"):
                    self.assertEqual(
                        input_role(certificate, case), ("server", "public_material")
                    )
                    self.assertEqual(
                        input_role(certificate, "LC"), ("server", "helper")
                    )
                self.assertEqual(
                    input_role("effect-1.json", case), ("server", "wire_effect_custody")
                )
                for wrong in (
                    "effect-2.json",
                    "response-6.http",
                    "checkpoints/B2M0/key.pem",
                ):
                    with self.assertRaises(c.Invalid):
                        input_role(wrong, case)

    def test_b2_response_projection_keeps_public_and_hazard_origins_distinct(
        self,
    ) -> None:
        import contract as c
        from synthetic_api import (
            b2_configuration,
            b2_create_request,
            b2_pem,
            b2_response,
        )

        public = "unit-public-server"
        ca = "unit-public-ca"
        for case in c.B2_CASES:
            canaries = {
                label: "gmi_" + label + "_" + "a" * 48
                for label in c.b2_channel_roles(case)
            }
            configuration = b2_configuration(case, ca, canaries)
            request = b2_create_request(configuration)
            self.assertEqual(len(request), 12 if configuration is None else 13)
            self.assertEqual(
                request["jwt_configuration"], {"alg": "RS256", "scopes": {}}
            )
            frozen = c.encode(request)
            for stage in c.B2_STAGES[case]:
                response = b2_response(case, stage, public, canaries)
                self.assertEqual(c.encode(request), frozen)
                self.assertEqual(response["client_secret"], canaries["G"])
                self.assertEqual(response["client_metadata"], {})
                self.assertEqual(response["async_approval_notification_channels"], [])
                self.assertEqual(response["organization_discovery_methods"], [])
                for field, form in zip(
                    ("signing_keys", "encryption_key"),
                    c.B2_RESPONSE_FORMS[case][c.B2_STAGES[case].index(stage)],
                    strict=True,
                ):
                    if form == "missing":
                        self.assertNotIn(field, response)
                    elif form == "null":
                        self.assertIsNone(response[field])
                    elif form == "empty":
                        self.assertEqual(
                            response[field], [] if field == "signing_keys" else {}
                        )
                    elif form == "public":
                        self.assertEqual(
                            response[field],
                            [{"cert": public}]
                            if field == "signing_keys"
                            else {"cert": public},
                        )
                if case == "B2S" and stage == "N":
                    self.assertEqual(
                        response["signing_keys"],
                        [{"cert": public, "private_key": b2_pem(canaries["HS"])}],
                    )
                    self.assertEqual(
                        response["encryption_key"], {"cert": b2_pem(canaries["ER"])}
                    )
                if case == "B2H":
                    self.assertNotIn(canaries["HE"], c.encode(response).decode())
                    self.assertEqual(configuration, {"cert": b2_pem(canaries["HE"])})

    def test_b2_missing_counter_objects_cannot_be_zero_filled(self) -> None:
        import contract as c

        observed = c.counters(True)
        observed.update({"received": 2, "admitted": 2, "completed": 2, "effects": 1})
        actual, design = c.b2_count_evidence(observed, True, "valid", "B2S_N")
        self.assertEqual(actual, observed)
        self.assertEqual(
            design,
            [
                {"field": field, "scope": "B2S_N", "reason": "not_observed_by_design"}
                for field in c.CLIENT_COUNTERS
            ],
        )
        missing, uncertainty = c.b2_count_evidence(None, True, "invalid", "B2S_N")
        self.assertIsNone(missing)
        self.assertEqual(uncertainty[:-1], design)
        self.assertEqual(
            uncertainty[-1],
            {
                "field": "observed_counts",
                "scope": "B2S_N",
                "reason": "required_evidence_unavailable",
            },
        )
        self.assertEqual(
            c.b2_count_evidence(None, False, "not_started", "B2S_R"), (None, [])
        )
        with self.assertRaises(c.Invalid):
            c.b2_count_evidence(c.counters(False), False, "not_started", "B2S_R")
        with self.assertRaises(c.Invalid):
            c.b2_count_evidence(None, True, "valid", "B2S_N")
        with self.assertRaises(c.Invalid):
            c.b2_count_evidence(c.b2_expected_counts(2, 1), True, "valid", "B2S_N")
        for field in c.COUNTERS:
            if field not in c.CLIENT_COUNTERS:
                for missing_value in (None, False):
                    with (
                        self.subTest(field=field, value=missing_value),
                        self.assertRaises(c.Invalid),
                    ):
                        c.b2_count_evidence(
                            {**observed, field: missing_value}, True, "invalid", "B2S_N"
                        )

    def test_b2_counts_and_service_are_typed_separately(self) -> None:
        """Source-derived expectations do not substitute for actual counters."""
        import contract as c

        expected = c.b2_expected_counts(2, 1)
        self.assertEqual(set(expected), set(c.COUNTERS))
        self.assertEqual(expected["received"], 2)
        self.assertEqual(expected["effects"], 1)
        for key in (*c.CLIENT_COUNTERS, "tls_connections", "tls_failures"):
            self.assertIsNone(expected[key])
        self.assertNotEqual(set(expected), set(c.BUDGET_FIELDS))
        absent: c.Record = {
            "exists": False,
            "revision": 0,
            "method": None,
            "secret_channel": None,
            "state_sha256": None,
            "effect_refs": [],
        }
        self.assertEqual(c.validate_b2_service(absent), absent)
        invalid_service_changes: tuple[c.Record, ...] = (
            {"revision": False},
            {"secret_channel": "absent"},
            {"effect_refs": ["effect-1"]},
            {"exists": 0},
        )
        for changes in invalid_service_changes:
            with self.assertRaises(c.Invalid):
                c.validate_b2_service({**absent, **changes})


class B2APITests(unittest.TestCase):
    def test_all_110_windows_preserve_one_effect_per_case(self) -> None:
        import contract as c
        from synthetic_api import (
            B2API,
            CLIENT_PATH,
            LifecycleAPI,
            b2_configuration,
            b2_create_request,
            b2_response,
        )

        arrivals = effects = windows = 0
        for case in c.B2_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                base = cast(LifecycleAPI, LifecycleAPITests().fixture(root))
                api = B2API.__new__(B2API)
                api.__dict__.update(base.__dict__)
                api.journal.case_id = case
                api.journal.suite = c.B2_SUITE_CONTRACT
                api.canaries = {
                    label: "gmi_" + label + "_" + str(index) * 48
                    for index, label in enumerate(c.b2_channel_roles(case), 1)
                }
                api.certificate = "unit-public-server"
                api.ca_certificate = "unit-public-ca"
                api.configuration = b2_configuration(
                    case, api.ca_certificate, api.canaries
                )
                api.response_observations = []
                self.assertIsNone(api.binding()["state_sha256"])
                original_effect: bytes | None = None
                for row in (item for item in c.B2_COMMANDS if item.case_id == case):
                    windows += 1
                    api.open_window(row.checkpoint)
                    api.journal.checkpoint = row.checkpoint
                    with self.assertRaises(c.Invalid):
                        api.open_window(row.checkpoint)
                    for step in c.B2_WINDOWS.get(row.checkpoint, ()):
                        create = step == "CREATE"
                        method = "POST" if create else "GET"
                        target = "/api/v2/clients" if create else CLIENT_PATH
                        body = (
                            c.encode(b2_create_request(api.configuration))
                            if create
                            else b""
                        )
                        before = api.binding()
                        with self.assertRaises(c.Invalid):
                            api.handle(
                                "PATCH", target, body, "connection", "unexpected"
                            )
                        self.assertEqual(api.binding(), before)
                        api.counts["received"] += 1
                        request = "request-" + str(api.counts["received"])
                        status, response = api.handle(
                            method, target, body, "connection", request
                        )
                        self.assertEqual(status, 201 if create else 200)
                        self.assertEqual(
                            response,
                            b2_response(case, row.stage, api.certificate, api.canaries),
                        )
                        if original_effect is None:
                            original_effect = (root / "effect-1.json").read_bytes()
                        self.assertEqual(
                            (root / "effect-1.json").read_bytes(), original_effect
                        )
                        self.assertEqual(
                            api.binding()["state_sha256"], c.sha256(original_effect)
                        )
                        api.counts["completed"] += 1
                    with self.assertRaises(c.Invalid):
                        api.handle("GET", CLIENT_PATH, b"", "connection", "extra")
                    api.drain_window()
                self.assertEqual(api.counts["effects"], 1)
                self.assertEqual(len(list(root.glob("effect-*.json"))), 1)
                self.assertEqual(
                    api.counts["received"], 5 if case in ("B2P", "B2H") else 4
                )
                with self.assertRaises(c.Invalid):
                    api.open_window(case + "_B_01")
                arrivals += api.counts["received"]
                effects += api.counts["effects"]
        self.assertEqual((windows, arrivals, effects), (110, 22, 5))


class B2FinalRecordTests(unittest.TestCase):
    """Closed B2 terminal and finding records remain independent of old profiles."""

    def test_terminal_preserves_proof_exclusion_and_independent_failure_causes(
        self,
    ) -> None:
        import contract as c

        terminal: c.Record = {
            "schema": "b2_terminal_v1",
            "suite": c.B2_SUITE,
            "profile": c.B2_PROFILE,
            "result": "proof_complete_hazards_excluded",
            "proof_completion": "complete",
            "operation_admissibility": "exclusions_required",
            "source_hashes": {name: "0" * 64 for name in c.B2_SOURCES},
            "run_ref": "run.json",
            "summary_ref": "summary.json",
            "run_sha256": "1" * 64,
            "summary_sha256": "2" * 64,
            "primary_safe_code": None,
            "finalization_safe_code": None,
            "settlement": "pending",
        }
        self.assertEqual(
            c.validate_b2_terminal(c.strict_json(c.encode(terminal))), terminal
        )
        changes: tuple[c.Record, ...] = (
            {"result": "valid_pass"},
            {"operation_admissibility": "candidate_admissible"},
            {"settlement": "verified_complete"},
            {"primary_safe_code": "lost_original"},
            {"run_sha256": None},
            {"omission": "pass"},
        )
        for change in changes:
            with self.subTest(change=change), self.assertRaises(c.Invalid):
                c.validate_b2_terminal({**terminal, **change})
        negative = {
            **terminal,
            "result": "invalid",
            "proof_completion": "incomplete",
            "operation_admissibility": "blocked",
            "settlement": "quarantined",
            "run_sha256": None,
            "primary_safe_code": "lost_original",
            "finalization_safe_code": "failed_final_hash",
        }
        self.assertEqual(c.validate_b2_terminal(negative), negative)
        self.assertEqual(negative["primary_safe_code"], "lost_original")
        for old in (c.LEGACY_CONTRACT, c.LIFECYCLE_SUITE_CONTRACT, c.C5_SUITE_CONTRACT):
            with self.assertRaises(c.Invalid):
                c.validate_summary(terminal, old)
        with self.assertRaises(c.Invalid):
            c.validate_c5_terminal(terminal)

    def test_completion_keeps_whole_reservation_and_rejects_counter_substitution(
        self,
    ) -> None:
        import contract as c

        observed: c.Record = dict(
            zip(c.BUDGET_FIELDS, (62, 62, 0, 16, 0, 0, 100), strict=True)
        )
        complete: c.Record = {
            "schema": "b2_completion_v1",
            "grant": c.B2_SUITE_CONTRACT.grant,
            "source_hashes": {name: "0" * 64 for name in c.B2_SOURCES},
            "status": "verified_complete",
            "completion_kind": "hazards_excluded",
            "observed": observed,
            "reserved": dict(c.B2_SUITE_CONTRACT.limits),
            "final_manifest_ref": "final-evidence.json",
            "final_manifest_sha256": "3" * 64,
            "primary_safe_code": None,
            "finalization_safe_code": None,
        }
        self.assertEqual(
            c.validate_b2_external_completion(c.strict_json(c.encode(complete))),
            complete,
        )
        changes: tuple[c.Record, ...] = (
            {"observed": c.b2_expected_counts(62, 16)},
            {"observed": {**observed, "effects": 17}},
            {"observed": {**observed, "received": None}},
            {"observed": {**observed, "reconciliations": False}},
            {"observed": {**observed, "additional_received": 1}},
            {"reserved": {field: 0 for field in c.BUDGET_FIELDS}},
            {"reserved": observed},
            {"observed": None},
            {"final_manifest_ref": None, "final_manifest_sha256": None},
            {"completion_kind": "none"},
            {"grant": c.C5_SUITE_CONTRACT.grant},
        )
        for change in changes:
            with self.subTest(change=change), self.assertRaises(c.Invalid):
                c.validate_b2_external_completion({**complete, **change})
        quarantine = {
            **complete,
            "status": "quarantined",
            "completion_kind": "none",
            "observed": None,
            "final_manifest_ref": None,
            "final_manifest_sha256": None,
            "primary_safe_code": None,
            "finalization_safe_code": "failed_settlement",
        }
        self.assertEqual(c.validate_b2_external_completion(quarantine), quarantine)
        self.assertEqual(c.mapping(quarantine["reserved"]), c.B2_SUITE_CONTRACT.limits)

    def test_findings_reject_channel_scope_and_original_owner_substitution(
        self,
    ) -> None:
        import contract as c

        finding: c.Record = {
            "case_id": "B2S",
            "stage_id": "N",
            "command_id": "B2S_N_01",
            "channel": "HS",
            "artifact_ref": "B2S/outputs/work/b2-n-read.tfplan",
            "artifact_sha256": "1" * 64,
            "container_member": "tfstate",
            "location_kind": "json_pointer",
            "location": "/resources/0/instances/0/attributes/signing_keys/0/private_key",
            "origin": "state",
            "origin_ref": "B2S/inputs/response-3.http",
            "expected": True,
            "disposition": "expected_hazard",
        }
        manifest: c.Record = {
            "schema": "b2_findings_v1",
            "case_id": "B2S",
            "checkpoint_id": "B2S_N_01",
            "source_hashes": {name: "0" * 64 for name in c.B2_SOURCES},
            "originals_manifest_ref": "checkpoints/B2S_N_01/manifest.json",
            "originals_manifest_sha256": "2" * 64,
            "findings": [finding],
            "complete": True,
        }
        self.assertEqual(
            c.validate_b2_finding_manifest(c.strict_json(c.encode(manifest))), manifest
        )
        for channel in ("T", "G", "ER", "HE", "B2H_HE", "LC_login_v1", "unregistered"):
            with self.subTest(channel=channel), self.assertRaises(c.Invalid):
                c.validate_b2_finding({**finding, "channel": channel})
        invalid_findings: tuple[c.Record, ...] = (
            {"command_id": "B2S_B_06", "stage_id": "B"},
            {"origin_ref": None},
            {"origin": "unexpected"},
            {"case_id": "B2M"},
            {"container_member": "../tfstate"},
            {"expected": 1},
        )
        for change in invalid_findings:
            with self.subTest(change=change), self.assertRaises(c.Invalid):
                c.validate_b2_finding({**finding, **change})
        invalid_manifests: tuple[tuple[str, c.JSON], ...] = (
            ("findings", [finding, finding]),
            ("originals_manifest_ref", "checkpoints/B2H_B_06/manifest.json"),
            ("complete", 1),
        )
        for field, replacement in invalid_manifests:
            with self.subTest(field=field), self.assertRaises(c.Invalid):
                c.validate_b2_finding_manifest({**manifest, field: replacement})
        forbidden = {
            **finding,
            "channel": "ER",
            "origin": "unexpected",
            "origin_ref": None,
            "expected": False,
            "disposition": "forbidden_secret",
        }
        self.assertEqual(c.validate_b2_finding(forbidden), forbidden)
        cross_case = {
            **forbidden,
            "channel": "B2H_HE",
            "disposition": "unexpected_hazard",
        }
        self.assertEqual(c.validate_b2_finding(cross_case), cross_case)


class B2ResultTests(unittest.TestCase):
    def stage(self, case: str, stage: str) -> contract.Record:
        import contract as c

        rows = [
            row for row in c.B2_COMMANDS if row.case_id == case and row.stage == stage
        ]
        hazard = case in c.B2_HAZARD_CASES
        control_pending = case == "B2S" and stage == "B"
        counts = c.b2_expected_counts(2 if stage == "B" else 1, int(stage == "B"))
        counts["tls_connections"] = 2 if stage == "B" else 1
        counts["tls_failures"] = 0
        hashes: c.Record = {name: "0" * 64 for name in c.B2_SOURCES}
        binding: c.Record = {
            "source_hashes": hashes,
            "fixture_sha256": "0" * 64,
            "lock_sha256": "0" * 64,
            "regular_inputs_manifest_sha256": "1" * 64,
            "configuration_sha256": "2" * 64,
            "configuration_origin": c.B2_CONFIG_KINDS[case],
            "public_material_refs": {
                "server_certificate": case + "/inputs/server.pem",
                "ca_certificate": case + "/inputs/ca.pem",
            },
            "channel_roles": c.b2_channel_roles(case),
            "input_epoch": 0,
        }
        state: c.Record = {
            "state_ref": case + "/outputs/work/terraform.tfstate",
            "state_sha256": "3" * 64,
            "backup_ref": None,
            "backup_sha256": None,
            "lineage": "unit-lineage",
            "serial": 0,
            "client_id": "gmi-synthetic-client",
            "signing_value": "empty",
            "encryption_value": "empty",
            "service_revision": 1,
            "checkpoint_ref": "checkpoints/" + rows[-1].checkpoint + "/manifest.json",
        }
        before: c.Record = dict(state)
        if stage == "B":
            before = {
                **before,
                "state_ref": None,
                "state_sha256": None,
                "lineage": None,
                "serial": None,
                "client_id": None,
                "signing_value": "absent_before_create",
                "encryption_value": "absent_before_create",
                "service_revision": 0,
                "checkpoint_ref": "checkpoints/" + case + "0/manifest.json",
            }
        checkpoints = ([case + "0"] if stage == "B" else []) + [
            row.checkpoint for row in rows
        ]
        offset = 0 if stage == "B" else c.B2_STAGES[case].index(stage) + 1
        return {
            "case_id": case,
            "stage_id": stage,
            "classification": c.b2_selector(case)["classification"],
            "validity": "valid",
            "operation_result": "expected",
            "omission": "fail" if hazard else "pass",
            "admissibility": "forbidden" if hazard else "candidate_admissible",
            "control_result": "blocked"
            if control_pending
            else "pass"
            if hazard
            else "not_applicable",
            "proof_result": "not_started"
            if control_pending
            else "hazard_control_complete"
            if hazard
            else "normal_complete",
            "expected_exits": [c.b2_expected_exit(row) for row in rows],
            "actual_exits": [c.b2_expected_exit(row) for row in rows],
            "expected_counts": c.b2_expected_counts(
                2 if stage == "B" else 1, int(stage == "B")
            ),
            "observed_counts": counts,
            "uncertainties": c.b2_count_evidence(
                counts, True, "valid", case + "_" + stage
            )[1],
            "input_binding": binding,
            "before_state": before,
            "after_state": state,
            "response_refs": [
                case + "/inputs/response-" + str(number) + ".http"
                for number in range(offset + 1, offset + (3 if stage == "B" else 2))
            ],
            "checkpoint_refs": [
                {
                    "checkpoint_id": checkpoint,
                    "path": "checkpoints/" + checkpoint + "/manifest.json",
                    "sha256": "4" * 64,
                    "physical_count": 1,
                    "physical_bytes": 1,
                    "sequence_start": index,
                    "sequence_end": index + 1,
                    "complete": True,
                }
                for index, checkpoint in enumerate(checkpoints)
            ],
            "finding_refs": [
                "checkpoints/" + row.checkpoint + "/findings.json" for row in rows
            ],
            "artifact_completeness": "complete",
            "primary_safe_code": None,
            "finalization_safe_code": None,
        }

    def unstarted(self, case: str, stage: str) -> contract.Record:
        import contract as c

        value = self.stage(case, stage)
        value.update(
            {
                "validity": "not_started",
                "operation_result": "blocked",
                "omission": "blocked",
                "admissibility": "blocked",
                "control_result": "blocked",
                "proof_result": "not_started",
                "artifact_completeness": "not_started",
                "actual_exits": [
                    c.b2_expected_exit(row, not_started=True)
                    for row in c.B2_COMMANDS
                    if row.case_id == case and row.stage == stage
                ],
                "observed_counts": None,
                "uncertainties": [],
                "input_binding": None,
                "before_state": None,
                "after_state": None,
                "response_refs": [],
                "checkpoint_refs": [],
                "finding_refs": [],
            }
        )
        return value

    def case(self, case: str) -> contract.Record:
        import contract as c

        stages: list[c.JSON] = [self.stage(case, stage) for stage in c.B2_STAGES[case]]
        last = c.mapping(stages[-1])
        counts = c.b2_expected_counts(len(c.B2_STAGES[case]) + 1, 1)
        counts["tls_connections"] = len(c.B2_STAGES[case]) + 1
        counts["tls_failures"] = 0
        return {
            "case_id": case,
            "classification": c.b2_selector(case)["classification"],
            "stages": stages,
            **{
                key: last[key]
                for key in (
                    "validity",
                    "omission",
                    "admissibility",
                    "control_result",
                    "proof_result",
                    "artifact_completeness",
                    "primary_safe_code",
                    "finalization_safe_code",
                )
            },
            "expected_counts": c.b2_expected_counts(len(c.B2_STAGES[case]) + 1, 1),
            "observed_counts": counts,
            "uncertainties": c.b2_count_evidence(counts, True, "valid", case)[1],
        }

    def test_complete_cases_and_pre_injection_exclusion_round_trip(self) -> None:
        import contract as c

        stages = 0
        for case in c.B2_CASES:
            value = self.case(case)
            self.assertEqual(
                c.validate_b2_case_result(c.strict_json(c.encode(value)), case), value
            )
            stages += len(c.sequence(value["stages"]))
            if case in c.B2_HAZARD_CASES:
                self.assertEqual(value["omission"], "fail")
                self.assertEqual(value["admissibility"], "forbidden")
                self.assertEqual(value["proof_result"], "hazard_control_complete")
                with self.assertRaises(c.Invalid):
                    c.validate_b2_case_result({**value, "omission": "pass"}, case)
            for stage in c.B2_STAGES[case]:
                pending = self.unstarted(case, stage)
                self.assertEqual(
                    c.validate_b2_stage_result(
                        c.strict_json(c.encode(pending)), case, stage
                    ),
                    pending,
                )
        initial = self.stage("B2S", "B")
        self.assertEqual(initial["proof_result"], "not_started")
        self.assertEqual(initial["control_result"], "blocked")
        self.assertEqual(initial["omission"], "fail")
        self.assertEqual(stages, 17)

    def test_closed_stage_fields_counts_exits_and_owners(self) -> None:
        import contract as c

        changes: tuple[tuple[str, c.JSON], ...] = (
            ("classification", "normal"),
            ("omission", "pass"),
            ("admissibility", "candidate_admissible"),
            ("control_result", "not_applicable"),
            ("proof_result", "normal_complete"),
            ("artifact_completeness", "incomplete"),
            ("primary_safe_code", "unexpected_error"),
            ("finalization_safe_code", "write_failed"),
            ("input_binding", None),
            ("before_state", None),
            ("after_state", None),
            ("observed_counts", None),
            ("uncertainties", []),
            ("response_refs", ["B2H/inputs/response-3.http"]),
            ("checkpoint_refs", []),
            ("finding_refs", ["checkpoints/B2S_B_10/findings.json"]),
        )
        for field, replacement in changes:
            with self.subTest(field=field), self.assertRaises(c.Invalid):
                c.validate_b2_stage_result(
                    {**self.stage("B2S", "N"), field: replacement}, "B2S", "N"
                )
        for field, replacement in (
            ("received", True),
            ("attempted", 0),
            ("tls_failures", None),
            ("effects", 1),
            ("additional_received", 1),
            ("completed", 0),
        ):
            stage = self.stage("B2S", "N")
            c.mapping(stage["observed_counts"])[field] = replacement
            with self.assertRaises(c.Invalid):
                c.validate_b2_stage_result(stage, "B2S", "N")
        for mutation in (
            "wrong_exit",
            "unstarted_gap",
            "extra_field",
            "duplicate_checkpoint",
        ):
            stage = self.stage("B2M", "N")
            if mutation == "wrong_exit":
                c.mapping(c.sequence(stage["actual_exits"])[0])["exit"] = 2
            elif mutation == "unstarted_gap":
                c.mapping(c.sequence(stage["actual_exits"])[0]).update(
                    {
                        "exit": None,
                        "not_started": True,
                    }
                )
            elif mutation == "extra_field":
                stage["skip_hazard"] = False
            else:
                manifests = c.sequence(stage["checkpoint_refs"])
                manifests[1] = manifests[0]
            with self.assertRaises(c.Invalid):
                c.validate_b2_stage_result(stage, "B2M", "N")

    def test_required_loss_has_whole_null_bindings_and_separate_causes(self) -> None:
        import contract as c

        value = self.unstarted("B2H", "N")
        first = next(
            row for row in c.B2_COMMANDS if row.case_id == "B2H" and row.stage == "N"
        )
        c.sequence(value["actual_exits"])[0] = {
            "command_id": first.checkpoint,
            "exit": None,
            "signal": 9,
            "not_started": False,
        }
        value.update(
            {
                "validity": "invalid",
                "proof_result": "invalid",
                "artifact_completeness": "incomplete",
                "primary_safe_code": "capture_lost",
                "finalization_safe_code": "write_failed",
            }
        )
        uncertainties = c.b2_count_evidence(None, True, "invalid", "B2H_N")[1]
        uncertainties.extend(
            {
                "field": field,
                "scope": "B2H_N",
                "reason": "required_evidence_unavailable",
            }
            for field in ("input_binding", "before_state", "after_state")
        )
        value["uncertainties"] = uncertainties
        self.assertEqual(
            c.validate_b2_stage_result(c.strict_json(c.encode(value)), "B2H", "N"),
            value,
        )
        with self.assertRaises(c.Invalid):
            c.validate_b2_stage_result(
                {**value, "before_state": {"serial": None}}, "B2H", "N"
            )
        with self.assertRaises(c.Invalid):
            c.validate_b2_stage_result(
                {**value, "observed_counts": {name: 0 for name in c.COUNTERS}},
                "B2H",
                "N",
            )
        with self.assertRaises(c.Invalid):
            c.validate_b2_stage_result({**value, "validity": "valid"}, "B2H", "N")

    def test_case_count_drift_and_stopped_suffix_cannot_complete(self) -> None:
        import contract as c

        for mutation in ("sum", "extra_stage", "order", "gap", "hazard_pass"):
            value = self.case("B2H")
            stages = c.sequence(value["stages"])
            if mutation == "sum":
                c.mapping(value["observed_counts"])["received"] = 6
            elif mutation == "extra_stage":
                stages.append(stages[-1])
            elif mutation == "order":
                stages[1], stages[2] = stages[2], stages[1]
            elif mutation == "gap":
                stages[1] = self.unstarted("B2H", "N")
            else:
                c.mapping(stages[0])["omission"] = "pass"
            with self.assertRaises(c.Invalid):
                c.validate_b2_case_result(value, "B2H")


class B2CheckpointTests(unittest.TestCase):
    def checkpoint(self, checkpoint: str) -> contract.Record:
        import contract as c

        case = checkpoint[:3]
        initial = checkpoint == case + "0"
        row = None if initial else c.b2_command(checkpoint)
        stage = "B" if row is None else row.stage
        template = B2ResultTests().stage(case, stage)
        first = B2ResultTests().stage(case, "B")
        order = [name for name in c.B2_CHECKPOINT_IDS if name.startswith(case)]
        index = order.index(checkpoint)
        apply_index = order.index(case + "_B_08")
        before = dict(
            c.mapping(first["before_state" if index <= apply_index else "after_state"])
        )
        after = dict(
            c.mapping(first["before_state" if index < apply_index else "after_state"])
        )
        before["checkpoint_ref"] = (
            "checkpoints/" + order[max(0, index - 1)] + "/manifest.json"
        )
        after["checkpoint_ref"] = "checkpoints/" + checkpoint + "/manifest.json"
        absent: c.Record = {
            "exists": False,
            "revision": 0,
            "method": None,
            "secret_channel": None,
            "state_sha256": None,
            "effect_refs": [],
        }
        created: c.Record = {
            "exists": True,
            "revision": 1,
            "method": "client_secret_post",
            "secret_channel": "G",
            "state_sha256": "5" * 64,
            "effect_refs": ["effect-1"],
        }
        provider_ran = index >= order.index(case + "_B_04")
        counts = c.counters(provider_ran)
        responses: list[c.JSON] = []
        steps = c.B2_WINDOWS.get(checkpoint, ())
        counts["received"] = counts["admitted"] = counts["completed"] = len(steps)
        counts["tls_connections"] = len(steps)
        counts["effects"] = int("CREATE" in steps)
        for ordinal, step in enumerate(steps, 1):
            create = step == "CREATE"
            signing, encryption = c.B2_RESPONSE_FORMS[case][
                c.B2_STAGES[case].index(stage)
            ]
            responses.append(
                {
                    "case_id": case,
                    "stage_id": stage,
                    "command_id": checkpoint,
                    "request_ordinal": ordinal,
                    "route": "create" if create else "full_read",
                    "status": 201 if create else 200,
                    "request_ref": case + "/inputs/request-" + str(ordinal) + ".http",
                    "response_ref": case + "/inputs/response-" + str(ordinal) + ".http",
                    "request_sha256": "6" * 64,
                    "response_sha256": "7" * 64,
                    "service_revision": 1,
                    "effect_ref": case + "/inputs/effect-1.json",
                    "signing_form": signing,
                    "encryption_form": encryption,
                    "flatten_target": not create,
                }
            )
        hazard = case in c.B2_HAZARD_CASES
        injected = hazard and index >= order.index(
            "B2S_N_01" if case == "B2S" else "B2H_B_06"
        )
        binding = c.mapping(template["input_binding"])
        sources = c.mapping(binding["source_hashes"])
        return {
            "schema": "b2_checkpoint_v1",
            "run_id": "unit-b2-run",
            "evidence_profile": c.B2_PROFILE,
            "case_id": case,
            "checkpoint_id": checkpoint,
            "predecessor_manifest_sha256": None if initial else "8" * 64,
            "source_hashes": sources,
            "bundle_manifest_sha256": c.QUALIFIED_BUNDLE_HASH,
            "fixture_hashes": {name: sources[name] for name in c.B2_FIXTURES},
            "input_binding": binding,
            "starting_state": before,
            "ending_state": after,
            "service_before": absent if index <= apply_index else created,
            "service_after": absent if index < apply_index else created,
            "commands": []
            if row is None
            else [
                {
                    "expected": c.b2_expected_exit(row),
                    "actual": c.b2_expected_exit(row),
                }
            ],
            "artifacts": [
                {
                    "logical_class": "fixture",
                    "expected": True,
                    "exists": True,
                    "bytes": 1,
                    "sha256": "0" * 64,
                    "format": "text",
                    "check": "clear",
                    "completeness": "complete",
                    "original_path": case + "/outputs/work/main.tf",
                    "copy_path": "checkpoints/" + checkpoint + "/outputs/work/main.tf",
                    "copy_sha256": "0" * 64,
                    "mirror_target": None,
                    "mirror_target_sha256": None,
                }
            ],
            "producer_windows": [
                {
                    "producer_id": owner,
                    "producer_epoch": "unit-epoch",
                    "first_seq": 1,
                    "final_seq": 1,
                    "produced": 1,
                    "delivered": 1,
                    "lost": 0,
                    "original_sha256": "9" * 64,
                    "original_bytes": 1,
                }
                for owner in c.PRODUCERS
            ],
            "counts": counts,
            "uncertainty": c.b2_count_evidence(
                counts, provider_ran, "valid", checkpoint
            )[1],
            "validity": "valid",
            "omission": "fail" if hazard else "pass",
            "sealed": True,
            "stage_id": "initial" if initial else stage,
            "b2_selector": c.b2_selector(case),
            "response_observations": responses,
            "operation_result": "expected",
            "completion_state": "complete",
            "admissibility": "forbidden" if hazard else "candidate_admissible",
            "control_result": "pass"
            if injected
            else "blocked"
            if hazard
            else "not_applicable",
            "proof_result": "hazard_control_complete"
            if injected
            else "not_started"
            if hazard
            else "normal_complete",
            "finding_manifest_refs": []
            if initial
            else ["checkpoints/" + checkpoint + "/findings.json"],
            "primary_safe_code": None,
            "finalization_safe_code": None,
        }

    def test_all_115_checkpoint_boundaries_preserve_frozen_dispositions(self) -> None:
        import contract as c

        for checkpoint in c.B2_CHECKPOINT_IDS:
            with self.subTest(checkpoint=checkpoint):
                value = self.checkpoint(checkpoint)
                self.assertEqual(
                    c.validate_b2_checkpoint(c.strict_json(c.encode(value))), value
                )
                if checkpoint.startswith(("B2S", "B2H")):
                    self.assertEqual(value["omission"], "fail")
        for checkpoint in ("B2H0", "B2H_B_05", "B2S_B_10"):
            self.assertEqual(self.checkpoint(checkpoint)["control_result"], "blocked")

    def test_checkpoint_rejects_mixed_identity_graph_or_incomplete_seal(self) -> None:
        import contract as c

        changes: tuple[tuple[str, c.JSON], ...] = (
            ("schema", c.C5_CHECKPOINT_SCHEMA),
            ("evidence_profile", c.C5_PROFILE),
            ("case_id", "B2M"),
            ("stage_id", "R"),
            ("checkpoint_id", "B2H_N_01"),
            ("b2_selector", c.b2_selector("B2H")),
            ("source_hashes", {}),
            ("fixture_hashes", {}),
            ("bundle_manifest_sha256", "f" * 64),
            ("predecessor_manifest_sha256", None),
            ("input_binding", None),
            ("starting_state", None),
            ("ending_state", None),
            ("service_after", None),
            ("commands", []),
            ("response_observations", []),
            ("producer_windows", []),
            ("counts", None),
            ("uncertainty", []),
            ("sealed", False),
            ("omission", "pass"),
            ("admissibility", "candidate_admissible"),
            ("control_result", "blocked"),
            ("proof_result", "normal_complete"),
            ("finding_manifest_refs", []),
            ("primary_safe_code", "unit_unresolved"),
        )
        for field, change in changes:
            with self.subTest(field=field), self.assertRaises(c.Invalid):
                c.validate_b2_checkpoint({**self.checkpoint("B2S_N_01"), field: change})

    def test_negative_and_unavailable_originals_keep_independent_causes(self) -> None:
        import contract as c

        negative = self.checkpoint("B2S_N_01")
        negative.update(
            {
                "operation_result": "unexpected",
                "control_result": "fail",
                "proof_result": "valid_fail",
                "completion_state": "stopped",
                "primary_safe_code": "unit_wrong_response",
            }
        )
        self.assertEqual(c.validate_b2_checkpoint(negative), negative)
        invalid = self.checkpoint("B2S_N_01")
        invalid.update(
            {
                "validity": "invalid",
                "operation_result": "blocked",
                "omission": "blocked",
                "admissibility": "blocked",
                "control_result": "blocked",
                "proof_result": "invalid",
                "completion_state": "stopped",
                "sealed": False,
                "counts": None,
                "input_binding": None,
                "starting_state": None,
                "ending_state": None,
                "service_before": None,
                "service_after": None,
                "producer_windows": [],
                "artifacts": [],
                "finding_manifest_refs": [],
                "primary_safe_code": "unit_observation_loss",
                "finalization_safe_code": "unit_write_loss",
            }
        )
        uncertainty = c.b2_count_evidence(None, True, "invalid", "B2S_N_01")[1]
        uncertainty.extend(
            {
                "field": field,
                "scope": "B2S_N_01",
                "reason": "required_evidence_unavailable",
            }
            for field in (
                "input_binding",
                "starting_state",
                "ending_state",
                "service_before",
                "service_after",
                "producer_windows",
                "artifacts",
                "finding_manifest_refs",
            )
        )
        invalid["uncertainty"] = uncertainty
        self.assertEqual(
            c.validate_b2_checkpoint(c.strict_json(c.encode(invalid))), invalid
        )
        with self.assertRaises(c.Invalid):
            c.validate_b2_checkpoint({**invalid, "sealed": True})
        with self.assertRaises(c.Invalid):
            c.validate_b2_checkpoint({**invalid, "uncertainty": []})

    def test_incomplete_physical_rows_preserve_observations_without_a_success_seal(
        self,
    ) -> None:
        import contract as c

        observations: tuple[c.Record, ...] = (
            {
                "exists": False,
                "bytes": None,
                "sha256": None,
                "copy_path": None,
                "copy_sha256": None,
            },
            {"bytes": 40000000, "sha256": None, "copy_path": None, "copy_sha256": None},
            {"bytes": 123, "sha256": "1" * 64, "copy_path": None, "copy_sha256": None},
            {"bytes": 123, "sha256": "1" * 64, "copy_sha256": "2" * 64},
            {"bytes": 123, "sha256": "1" * 64, "copy_sha256": None, "check": "match"},
        )
        for observed in observations:
            value = self.checkpoint("B2H_B_06")
            value.update(
                {
                    "validity": "invalid",
                    "operation_result": "blocked",
                    "omission": "blocked",
                    "admissibility": "blocked",
                    "control_result": "blocked",
                    "proof_result": "invalid",
                    "completion_state": "stopped",
                    "sealed": False,
                    "primary_safe_code": "unit_decode_loss",
                    "finalization_safe_code": "unit_snapshot_loss",
                }
            )
            artifact = c.mapping(c.sequence(value["artifacts"])[0])
            artifact.update({"completeness": "incomplete", "check": "invalid"})
            artifact.update(observed)
            c.sequence(value["uncertainty"]).append(
                {
                    "field": "artifacts",
                    "scope": "B2H_B_06",
                    "reason": "required_evidence_unavailable",
                }
            )
            encoded = c.encode(value)
            self.assertEqual(c.validate_b2_checkpoint(c.strict_json(encoded)), value)
            self.assertEqual(c.encode(value), encoded)
            result_changes: tuple[tuple[str, c.JSON], ...] = (
                ("sealed", True),
                ("validity", "valid"),
                ("uncertainty", []),
            )
            for key, replacement in result_changes:
                with self.subTest(key=key), self.assertRaises(c.Invalid):
                    c.validate_b2_checkpoint({**value, key: replacement})
            artifact_changes: tuple[tuple[str, c.JSON], ...] = (
                ("check", "clear"),
                ("check", "absent"),
                ("copy_path", "checkpoints/B2C_B_06/outputs/work/main.tf"),
                ("copy_sha256", "not-a-hash"),
                ("sha256", "not-a-hash"),
                ("bytes", -1),
                ("format", "directory"),
                ("mirror_target", "/toolchain/other"),
            )
            for key, replacement in artifact_changes:
                wrong = c.mapping(c.strict_json(encoded))
                c.mapping(c.sequence(wrong["artifacts"])[0])[key] = replacement
                with self.subTest(artifact=key), self.assertRaises(c.Invalid):
                    c.validate_b2_checkpoint(wrong)

    def test_parent_dispatch_binds_fifteen_sources_before_child_validation(
        self,
    ) -> None:
        import contract as c

        for checkpoint in c.B2_CHECKPOINT_IDS:
            value = self.checkpoint(checkpoint)
            self.assertEqual(
                c.validate_checkpoint(value, suite=c.B2_SUITE_CONTRACT), value
            )
            for old in (c.LIFECYCLE_SUITE_CONTRACT, c.C5_SUITE_CONTRACT):
                with (
                    self.subTest(checkpoint=checkpoint, old=old.profile),
                    self.assertRaises(c.Invalid),
                ):
                    c.validate_checkpoint(value, suite=old)
        for case in ("LC", "C5C"):
            child = cast(c.Record, LifecycleSchemaTests().checkpoint())
            child["evidence_profile"] = c.B2_PROFILE
            child["source_hashes"] = {name: "0" * 64 for name in c.B2_SOURCES}
            if case == "C5C":
                child.update(
                    {
                        "schema": c.C5_CHECKPOINT_SCHEMA,
                        "case_id": case,
                        "checkpoint_id": case + "0",
                        "stage_id": "initial",
                        "variant": "nonempty",
                        "response_observations": [],
                        "operation_result": "pass",
                        "completion_state": "complete",
                    }
                )
                artifact = c.mapping(c.sequence(child["artifacts"])[0])
                artifact["original_path"] = "C5C/outputs/work/main.tf"
                artifact["copy_path"] = "checkpoints/C5C0/outputs/work/main.tf"
            self.assertEqual(
                c.validate_checkpoint(
                    c.strict_json(c.encode(child)), suite=c.B2_SUITE_CONTRACT
                ),
                child,
            )
            wrong_sources: tuple[c.Record, ...] = (
                {},
                {name: "0" * 64 for name in c.C5_SOURCES},
            )
            for sources in wrong_sources:
                with (
                    self.subTest(case=case, sources=len(sources)),
                    self.assertRaises(c.Invalid),
                ):
                    c.validate_checkpoint(
                        {**child, "source_hashes": sources}, suite=c.B2_SUITE_CONTRACT
                    )
            with self.assertRaises(c.Invalid):
                c.validate_checkpoint(
                    {**child, "b2_selector": c.b2_selector("B2M")},
                    suite=c.B2_SUITE_CONTRACT,
                )

    def test_complete_matching_artifact_remains_visible_when_boundary_invalid(
        self,
    ) -> None:
        import contract as c

        value = self.checkpoint("B2S_N_01")
        value.update(
            {
                "validity": "invalid",
                "sealed": False,
                "operation_result": "blocked",
                "omission": "blocked",
                "admissibility": "blocked",
                "control_result": "blocked",
                "proof_result": "invalid",
                "completion_state": "stopped",
                "primary_safe_code": "unit_failed_after_match",
            }
        )
        artifact = c.mapping(c.sequence(value["artifacts"])[0])
        artifact["check"] = "match"
        self.assertEqual(c.validate_checkpoint(value, suite=c.B2_SUITE_CONTRACT), value)
        self.assertEqual(c.mapping(c.sequence(value["artifacts"])[0])["check"], "match")
        with self.assertRaises(c.Invalid):
            c.validate_checkpoint({**value, "sealed": True}, suite=c.B2_SUITE_CONTRACT)


class B2CaseProjectionTests(unittest.TestCase):
    """G17AD section 8 results come from the admitted, sealed prefix."""

    def evidence(
        self,
        case: str,
        stop: str | None = None,
    ) -> tuple[
        dict[str, contract.Record], list[contract.JSON], dict[str, contract.Record]
    ]:
        import contract as c

        records: dict[str, c.Record] = {}
        admissions: list[c.JSON] = []
        references: dict[str, c.Record] = {}
        response_number = 0
        for name in (item for item in c.B2_CHECKPOINT_IDS if item.startswith(case)):
            record = B2CheckpointTests().checkpoint(name)
            for raw in c.sequence(record["response_observations"]):
                response = c.mapping(raw)
                response_number += 1
                # G17AD response filenames are case-global; ordinal is window-local.
                response["request_ref"] = (
                    case + "/inputs/request-" + str(response_number) + ".http"
                )
                response["response_ref"] = (
                    case + "/inputs/response-" + str(response_number) + ".http"
                )
            records[name] = c.validate_b2_checkpoint(record)
            cursor = len(references)
            references[name] = {
                "checkpoint_id": name,
                "path": "checkpoints/" + name + "/manifest.json",
                "sha256": c.sha256(c.encode(record)),
                "physical_count": 1,
                "physical_bytes": 1,
                "sequence_start": cursor,
                "sequence_end": cursor + 1,
                "complete": True,
            }
            if name != case + "0":
                admissions.append(
                    {
                        "case_id": case,
                        "checkpoint_id": name,
                        "actual_exit": c.b2_expected_exit(c.b2_command(name)),
                    }
                )
            if name == stop:
                break
        return records, admissions, references

    def test_sealed_normal_and_hazard_cases_reconcile_without_expected_count_substitution(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_case_result

        for case in c.B2_CASES:
            with self.subTest(case=case):
                records, admissions, references = self.evidence(case)
                result = b2_case_result(
                    case,
                    records,
                    admissions,
                    references,
                    namespace_started=True,
                    verified=True,
                )
                self.assertEqual(
                    result["proof_result"],
                    "hazard_control_complete"
                    if case in c.B2_HAZARD_CASES
                    else "normal_complete",
                )
                self.assertEqual(
                    c.mapping(result["observed_counts"])["received"],
                    len(c.B2_STAGES[case]) + 1,
                )
                self.assertEqual(c.mapping(result["observed_counts"])["effects"], 1)
                if case in c.B2_HAZARD_CASES:
                    self.assertEqual(result["omission"], "fail")
                    self.assertEqual(result["admissibility"], "forbidden")

    def test_admitted_but_unsealed_command_preserves_bootstrap_and_unstarted_suffix(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_case_result

        records, admissions, references = self.evidence("B2M", "B2M_B_10")
        admissions.append(
            {
                "case_id": "B2M",
                "checkpoint_id": "B2M_N_01",
                "actual_exit": {
                    "command_id": "B2M_N_01",
                    "exit": 2,
                    "signal": None,
                    "not_started": False,
                },
            }
        )
        result = b2_case_result(
            "B2M",
            records,
            admissions,
            references,
            namespace_started=True,
            verified=False,
            primary_safe_code="b2_command_failed",
            finalization_safe_code="b2_checkpoint_unavailable",
        )
        stages = [c.mapping(item) for item in c.sequence(result["stages"])]
        self.assertEqual(
            [item["validity"] for item in stages], ["valid", "invalid", "not_started"]
        )
        self.assertEqual(c.mapping(stages[0]["observed_counts"])["received"], 2)
        self.assertIsNone(stages[1]["observed_counts"])
        self.assertIsNone(result["observed_counts"])
        self.assertEqual(result["primary_safe_code"], "b2_command_failed")
        self.assertEqual(result["finalization_safe_code"], "b2_checkpoint_unavailable")
        self.assertFalse(
            c.mapping(c.sequence(stages[1]["actual_exits"])[0])["not_started"]
        )
        self.assertTrue(
            all(
                c.mapping(item)["not_started"]
                for item in c.sequence(stages[2]["actual_exits"])
            )
        )

    def test_admitted_unknown_exit_remains_invalid_and_started(self) -> None:
        import contract as c
        from run_proof import b2_case_result

        records, admissions, references = self.evidence("B2M", "B2M_N_04")
        admissions.append(
            {
                "case_id": "B2M",
                "checkpoint_id": "B2M_N_05",
                "actual_exit": None,
            }
        )
        result = b2_case_result(
            "B2M",
            records,
            admissions,
            references,
            namespace_started=True,
            verified=False,
            primary_safe_code="unowned_trace_event",
        )
        stages = [c.mapping(item) for item in c.sequence(result["stages"])]
        self.assertEqual(
            [item["validity"] for item in stages], ["valid", "invalid", "not_started"]
        )
        unknown = c.mapping(c.sequence(stages[1]["actual_exits"])[-1])
        self.assertEqual(
            unknown,
            {
                "command_id": "B2M_N_05",
                "exit": None,
                "signal": None,
                "not_started": False,
            },
        )
        self.assertIsNone(stages[1]["observed_counts"])
        self.assertEqual(stages[1]["artifact_completeness"], "incomplete")
        self.assertEqual(stages[1]["primary_safe_code"], "unowned_trace_event")
        self.assertEqual(result["proof_result"], "invalid")
        # The ordinary complete-exit contract must continue to reject this row.
        with self.assertRaisesRegex(c.Invalid, "^exit_completeness$"):
            c.validate_exit(unknown)

    def test_unknown_exit_boundaries_keep_admission_order_and_reject_completion(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_case_result, c5_case_result

        for row in c.B2_COMMANDS:
            with self.subTest(checkpoint=row.checkpoint):
                names = [
                    name for name in c.B2_CHECKPOINT_IDS if name.startswith(row.case_id)
                ]
                previous = names[names.index(row.checkpoint) - 1]
                records, admissions, references = self.evidence(row.case_id, previous)
                admissions.append(
                    {
                        "case_id": row.case_id,
                        "checkpoint_id": row.checkpoint,
                        "actual_exit": None,
                    }
                )
                value = b2_case_result(
                    row.case_id,
                    records,
                    admissions,
                    references,
                    namespace_started=True,
                    verified=False,
                    primary_safe_code="unowned_trace_event",
                )
                self.assertEqual(value["proof_result"], "invalid")
                for verified, cause in ((True, "unowned_trace_event"), (False, None)):
                    with self.assertRaises(c.Invalid):
                        b2_case_result(
                            row.case_id,
                            records,
                            admissions,
                            references,
                            namespace_started=True,
                            verified=verified,
                            primary_safe_code=cause,
                        )
                next_index = names.index(row.checkpoint) + 1
                if next_index < len(names):
                    next_id = names[next_index]
                    following: c.Record = {
                        "case_id": row.case_id,
                        "checkpoint_id": next_id,
                        "actual_exit": c.b2_expected_exit(c.b2_command(next_id)),
                    }
                    with self.assertRaises(c.Invalid):
                        b2_case_result(
                            row.case_id,
                            records,
                            [*admissions, following],
                            references,
                            namespace_started=True,
                            verified=False,
                            primary_safe_code="unowned_trace_event",
                        )
        # The same representation is confined to B2's retained C5C compatibility.
        raw_result, raw_checkpoints, raw_admissions = C5RunnerTests().case_evidence(
            "C5C"
        )
        checkpoints = cast(dict[str, c.Record], raw_checkpoints)
        admissions = cast(list[c.JSON], raw_admissions)
        last = "C5C_N_output"
        selected = [c.mapping(item) for item in admissions]
        position = next(
            i for i, item in enumerate(selected) if item["checkpoint_id"] == last
        )
        prefix = selected[: position + 1]
        prefix[-1] = {**prefix[-1], "actual_exit": None}
        kept = {
            name: record
            for name, record in checkpoints.items()
            if name == "C5C0" or name in {item["checkpoint_id"] for item in prefix[:-1]}
        }
        projected = c5_case_result(
            "C5C",
            None,
            kept,
            list(prefix),
            namespace_started=True,
            verified=False,
            b2=True,
        )
        self.assertEqual(projected["completion_state"], "stopped")
        self.assertEqual(c.validate_c5_result(projected, "C5C", b2=True), projected)
        with self.assertRaises(c.Invalid):
            c.validate_c5_result(projected, "C5C")
        self.assertIsNotNone(raw_result)

    def test_complete_negative_prefix_retains_measured_counts_and_first_cause(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_case_result

        records, admissions, references = self.evidence("B2M", "B2M_N_01")
        result = b2_case_result(
            "B2M",
            records,
            admissions,
            references,
            namespace_started=True,
            verified=False,
            primary_safe_code="b2_unexpected_persistence",
        )
        self.assertEqual(result["proof_result"], "valid_fail")
        self.assertEqual(c.mapping(result["observed_counts"])["received"], 3)
        self.assertEqual(result["primary_safe_code"], "b2_unexpected_persistence")
        self.assertIsNone(result["finalization_safe_code"])
        self.assertEqual(
            c.mapping(c.sequence(result["stages"])[-1])["validity"], "not_started"
        )

    def test_final_scan_failure_retains_completed_exits_with_invalid_evidence(
        self,
    ) -> None:
        # G17AD 8.1 requires finalization failures to retain actual execution.
        import contract as c
        from run_proof import b2_case_result

        for case in c.B2_CASES:
            with self.subTest(case=case):
                records, admissions, references = self.evidence(case)
                for name, reference in references.items():
                    if name != case + "0" and c.b2_command(name).stage != "B":
                        reference["complete"] = False
                result = b2_case_result(
                    case,
                    records,
                    admissions,
                    references,
                    namespace_started=True,
                    verified=True,
                    finalization_safe_code="unit_final_scan",
                )
                stages = [c.mapping(stage) for stage in c.sequence(result["stages"])]
                self.assertEqual(stages[0]["validity"], "valid")
                self.assertTrue(
                    all(stage["validity"] == "invalid" for stage in stages[1:])
                )
                self.assertTrue(
                    all(
                        stage["actual_exits"] == stage["expected_exits"]
                        for stage in stages
                    )
                )
                self.assertEqual(result["proof_result"], "invalid")
                self.assertEqual(result["finalization_safe_code"], "unit_final_scan")
                self.assertIsNone(result["observed_counts"])
                self.assertTrue(
                    all(
                        stage["observed_counts"] is None
                        and stage["omission"] == "blocked"
                        and stage["admissibility"] == "blocked"
                        for stage in stages[1:]
                    )
                )

    def test_late_scan_projection_cannot_resume_failed_execution_or_claim_later_pass(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_case_result

        for mutation in (
            "primary",
            "missing_finalization",
            "exit",
            "verified_refs",
            "later_pass",
        ):
            with self.subTest(mutation=mutation):
                records, admissions, references = self.evidence("B2M")
                complete = b2_case_result(
                    "B2M",
                    records,
                    admissions,
                    references,
                    namespace_started=True,
                    verified=True,
                )
                for name, reference in references.items():
                    if name != "B2M0" and c.b2_command(name).stage != "B":
                        reference["complete"] = False
                result = b2_case_result(
                    "B2M",
                    records,
                    admissions,
                    references,
                    namespace_started=True,
                    verified=True,
                    finalization_safe_code="unit_final_scan",
                )
                stages = c.sequence(result["stages"])
                normal = c.mapping(stages[1])
                if mutation == "primary":
                    normal["primary_safe_code"] = "b2_command_exit"
                elif mutation == "missing_finalization":
                    normal["finalization_safe_code"] = None
                elif mutation == "exit":
                    c.mapping(c.sequence(normal["actual_exits"])[0])["exit"] = 7
                elif mutation == "verified_refs":
                    for raw_reference in c.sequence(normal["checkpoint_refs"]):
                        c.mapping(raw_reference)["complete"] = True
                else:
                    stages[2] = c.sequence(complete["stages"])[2]
                with self.assertRaises(c.Invalid):
                    c.validate_b2_case_result(result, "B2M")


class B2ParentAdmissionTests(unittest.TestCase):
    def read_originals(
        self,
        evidence: Path,
        case: str,
        stage: str,
        *,
        omit_private: bool = False,
    ) -> tuple[
        dict[str, contract.Record], contract.Record, contract.Record, dict[str, str]
    ]:
        """Bind one N/R/E saved-plan fixture to physical, sealed upstream files."""
        import io
        import zipfile

        from test_artifact_scan import B2BinarySemanticTests, B2PlanTests, B2StateTests

        import contract as c
        from artifact_scan import Scanner, b2_live_state_binding, b2_state_original
        from isolation import input_role, write_private
        from synthetic_api import b2_create_request

        source = Path(__file__).resolve().parents[1]
        root = evidence
        records, hashes, _, channels = self.originals(root, case)
        sources = c.source_inventory(source, c.B2_SUITE_CONTRACT)
        inputs = root / case / "inputs"
        outputs = root / case / "outputs"

        def put(path: Path, data: bytes) -> None:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_private(path, data)

        configuration_value = c.strict_json(
            (inputs / "b2-configuration.json").read_bytes()
        )
        configuration = (
            None if configuration_value is None else c.mapping(configuration_value)
        )
        effect = {
            **b2_create_request(configuration),
            "client_id": "gmi-synthetic-client",
            "client_secret": channels["G"],
        }
        put(inputs / "effect-1.json", c.encode(effect))
        service = dict(
            c.mapping(
                B2CheckpointTests().checkpoint(case + "_" + stage + "_02")[
                    "service_after"
                ]
            )
        )
        service["state_sha256"] = c.sha256(c.encode(effect))
        c.validate_b2_service(service)
        baseline: Any = B2StateTests().state(case, "B", 1)
        baseline_raw = c.encode(baseline)
        b2_state_original(
            baseline_raw, case, "B", "public-server", "public-ca", channels, None
        )
        put(outputs / "work/terraform.tfstate", baseline_raw)
        baseline_state = b2_live_state_binding(
            outputs, case, case + "_B_08", "B", service
        )
        previous_stage = c.B2_STAGES[case][c.B2_STAGES[case].index(stage) - 1]
        previous_state = baseline
        backup = None
        serial = 1
        for completed_stage in c.B2_STAGES[case][1 : c.B2_STAGES[case].index(stage)]:
            candidate: Any = B2StateTests().state(case, completed_stage, serial)
            if candidate["resources"] != previous_state["resources"]:
                backup = c.encode(previous_state)
                serial += 1
                candidate["serial"] = serial
                previous_state = candidate
        previous_raw = c.encode(previous_state)
        (outputs / "work/terraform.tfstate").write_bytes(previous_raw)
        if backup is not None:
            put(outputs / "work/terraform.tfstate.backup", backup)
        state = b2_live_state_binding(
            outputs, case, case + "_" + stage + "_02", previous_stage, service
        )
        show: Any
        before: Any
        show, before = B2PlanTests().plan(case, stage)
        show["timestamp"] = "2026-09-08T00:00:00Z"

        def mask(value: Any) -> Any:
            if isinstance(value, list):
                return [mask(item) for item in value]
            if isinstance(value, dict):
                return {
                    key: mask(item)
                    for key, item in value.items()
                    if isinstance(item, (list, dict))
                }
            return False

        def sensitive(value: Any) -> dict[str, Any]:
            return {**mask(value), "encryption_key": True, "signing_keys": True}

        before["sensitive_values"] = sensitive(before["values"])
        for key in ("planned_values", "prior_state"):
            holder = show[key]["values"] if key == "prior_state" else show[key]
            for resource in holder.get("root_module", {}).get("resources", []):
                resource["sensitive_values"] = sensitive(resource["values"])
        for collection in ("resource_changes", "resource_drift"):
            for resource in show[collection]:
                detail = resource["change"]
                detail["before_sensitive"] = sensitive(detail["before"])
                detail["after_sensitive"] = sensitive(detail["after"])
        old_show: c.Record = {
            "format_version": "1.0",
            "terraform_version": c.TF_VERSION,
            "values": {"root_module": {"resources": [before]}},
        }
        (outputs / ("capture/" + previous_stage + "/show_state.stdout")).parent.mkdir(
            mode=0o700, parents=True, exist_ok=True
        )
        put(
            outputs / ("capture/" + previous_stage + "/show_state.stdout"),
            c.encode(old_show),
        )
        put(outputs / ("capture/" + stage + "/show_plan.stdout"), c.encode(show))
        binary_test = B2BinarySemanticTests()
        field = binary_test.protobuf_field
        packed = binary_test.packed

        def resource_change(detail: dict[str, Any], drift: bool) -> bytes:
            action = 3 if drift else 0
            data = field(1, action) if action else b""
            values = [detail["before"], detail["after"]] if drift else [detail["after"]]
            data += b"".join(field(2, field(1, packed(value))) for value in values)
            for number in (3, 4):
                for name in ("encryption_key", "signing_keys"):
                    data += field(number, field(1, field(1, name.encode())))
            return (
                field(8, b'provider["registry.terraform.io/auth0/auth0"]')
                + field(9, data)
                + field(13, b"auth0_client.synthetic")
                + (b"" if drift or omit_private else field(10, b"null"))
            )

        binary = (
            field(1, 3)
            + field(14, c.TF_VERSION.encode())
            + field(26, 1)
            + field(21, show["timestamp"].encode())
            + field(28, b"provisioning_token")
        )
        if show["applyable"]:
            binary += field(25, 1)
        if stage in ("R", "E"):
            binary += field(17, 2)
        for name, value in show["variables"].items():
            value = value["value"]
            kind = (
                b'"string"'
                if isinstance(value, str)
                else c.encode(["object", {key: "string" for key in value}]).rstrip(
                    b"\n"
                )
                if value is not None
                else None
            )
            payload = packed(None if value is None else [kind, value])
            binary += field(2, field(1, name.encode()) + field(2, field(1, payload)))
        binary += field(
            13,
            field(1, b"local")
            + field(3, b"default")
            + field(2, field(1, packed({"path": None, "workspace_dir": None}))),
        )
        for number, collection in ((3, "resource_changes"), (18, "resource_drift")):
            for item in show[collection]:
                binary += field(number, resource_change(item["change"], number == 18))
        members, _, _, _ = binary_test.binary_model(case, "B")
        refreshed = B2StateTests().state(case, stage, serial)
        members.update(
            {
                "tfplan": binary,
                "tfstate": c.encode(refreshed),
                "tfstate-prev": c.encode(
                    {**previous_state, "serial": 0, "lineage": ""}
                ),
            }
        )
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
            for name, data in members.items():
                archive.writestr(name, data)
        plan_raw = stream.getvalue()
        put(outputs / ("work/" + c.B2_PLAN_FILES[stage]), plan_raw)
        entries: list[c.JSON] = []
        for path in sorted(inputs.rglob("*")):
            name = path.relative_to(inputs).as_posix()
            producer, classification = input_role(name, case)
            directory = path.is_dir()
            entries.append(
                {
                    "path": name,
                    "sha256": None if directory else c.sha256(path.read_bytes()),
                    "type": "directory" if directory else "file",
                    "bytes": 0 if directory else path.stat().st_size,
                    "producer": producer,
                    "checkpoint_id": name.split("/")[1]
                    if name.startswith("checkpoints/")
                    else None,
                    "class": classification,
                }
            )
        registry: c.Record = {"schema": "b2_input_registry_v1", "entries": entries}
        binding = dict(c.mapping(B2ResultTests().stage(case, stage)["input_binding"]))
        binding.update(
            {
                "source_hashes": sources,
                "fixture_sha256": sources[c.B2_FIXTURES[0]],
                "lock_sha256": sources[c.B2_FIXTURES[1]],
                "configuration_sha256": c.sha256(
                    (inputs / "b2-configuration.json").read_bytes()
                ),
                "regular_inputs_manifest_sha256": c.sha256(c.encode(registry)),
            }
        )
        plan: c.Record = {
            "path": c.B2_PLAN_FILES[stage],
            "sha256": c.sha256(plan_raw),
            "bytes": len(plan_raw),
            "state": state,
            "input_binding": binding,
            "service": service,
            "consumed": False,
            "plan_checkpoint_ref": "checkpoints/"
            + case
            + "_"
            + stage
            + "_01/manifest.json",
            "show_checkpoint_ref": "checkpoints/"
            + case
            + "_"
            + stage
            + "_02/manifest.json",
            "show_sha256": c.sha256(c.encode(show)),
        }
        put(
            outputs / ("b2/" + case + "_" + stage + "_02.json"),
            c.encode(
                {
                    "checkpoint_id": case + "_" + stage + "_02",
                    "registry": registry,
                    "input_binding": binding,
                    "ending_state": state,
                    "service_after": service,
                    "plans": {stage: plan},
                }
            ),
        )
        names = [
            "work/main.tf",
            "work/.terraform.lock.hcl",
            "work/terraform.tfstate",
            ("work/" + c.B2_PLAN_FILES[stage]),
            ("capture/" + previous_stage + "/show_state.stdout"),
            ("capture/" + stage + "/show_plan.stdout"),
            "b2/" + case + "_" + stage + "_02.json",
        ]
        previous_show = next(
            row.checkpoint
            for row in c.B2_COMMANDS
            if row.case_id == case
            and row.stage == previous_stage
            and row.command == "show_state"
        )
        for identity in (
            case + "_B_08",
            previous_show,
            case + "_" + stage + "_01",
            case + "_" + stage + "_02",
        ):
            record = B2CheckpointTests().checkpoint(identity)
            artifacts: list[c.JSON] = []
            selected_names = (
                ["work/terraform.tfstate"]
                if identity == case + "_B_08"
                else [("capture/" + previous_stage + "/show_state.stdout")]
                if identity == previous_show
                else [("work/" + c.B2_PLAN_FILES[stage])]
                if identity == case + "_" + stage + "_01"
                else names
            )
            for name in selected_names:
                data = (
                    baseline_raw
                    if identity == case + "_B_08" and name == "work/terraform.tfstate"
                    else (outputs / name).read_bytes()
                )
                copy = root / "checkpoints" / identity / "outputs" / name
                put(copy, data)
                metadata = Scanner(channels, collect_locations=True).artifact(copy)
                artifacts.append(
                    {
                        **metadata,
                        "original_path": case + "/outputs/" + name,
                        "copy_path": copy.relative_to(root).as_posix(),
                        "copy_sha256": c.sha256(data),
                        "mirror_target": None,
                        "mirror_target_sha256": None,
                    }
                )
            record.update(
                {
                    "source_hashes": sources,
                    "fixture_hashes": {name: sources[name] for name in c.B2_FIXTURES},
                    "input_binding": binding,
                    "artifacts": artifacts,
                    "ending_state": baseline_state
                    if identity == case + "_B_08"
                    else state,
                    "service_after": service,
                }
            )
            if identity != case + "_B_08":
                record.update({"starting_state": state, "service_before": service})
            raw = c.encode(c.validate_checkpoint(record, suite=c.B2_SUITE_CONTRACT))
            put(root / "checkpoints" / identity / "manifest.json", raw)
            records[identity] = record
            hashes[identity] = c.sha256(raw)
        put(
            inputs / ("checkpoints/" + case + "_" + stage + "_03/input-binding.json"),
            c.encode(binding),
        )
        return records, hashes, registry, channels

    def originals(
        self,
        evidence: Path,
        case: str,
    ) -> tuple[
        dict[str, contract.Record], contract.Record, contract.Record, dict[str, str]
    ]:
        """Build physical sealed bootstrap evidence without running an engine."""
        import io
        import zipfile

        from test_artifact_scan import B2BinarySemanticTests, B2PlanTests, B2StateTests

        import contract as c
        from isolation import input_role, write_private

        source = Path(__file__).resolve().parents[1]
        hashes = c.source_inventory(source, c.B2_SUITE_CONTRACT)
        channels = B2StateTests().channels(case)
        plan_test = B2PlanTests()
        show = plan_test.bootstrap(case)
        show["timestamp"] = "2026-09-08T00:00:00Z"
        resource = c.mapping(
            c.sequence(
                c.mapping(c.mapping(show["planned_values"])["root_module"])["resources"]
            )[0]
        )
        values = c.mapping(resource["values"])
        client = c.mapping(
            c.mapping(
                c.mapping(
                    c.mapping(plan_test.schema()["provider_schemas"])[c.PROVIDER]
                )["resource_schemas"]
            )["auth0_client"]
        )
        attributes = c.mapping(c.mapping(client["block"])["attributes"])
        for name, item in attributes.items():
            attribute = c.mapping(item)
            if "type" in attribute:
                continue
            value = values[name]
            kind: c.JSON = "string"
            if type(value) is bool:
                kind = "bool"
            elif isinstance(value, list):
                kind = ["list", "string"]
            elif name == "unrelated_nested":
                kind = ["object", {"inner": ["tuple", ["bool", "string"]]}]
            elif isinstance(value, dict):
                kind = ["map", "string"]
            attribute["type"] = kind

        def empty_mask(value: c.JSON) -> c.JSON:
            if isinstance(value, list):
                return [empty_mask(item) for item in value]
            if isinstance(value, dict):
                return {
                    key: empty_mask(item)
                    for key, item in value.items()
                    if isinstance(item, (list, dict))
                }
            return False

        mask = c.mapping(empty_mask(values))
        sensitivity: c.Record = {**mask, "signing_keys": True, "encryption_key": True}
        resource["sensitive_values"] = sensitivity
        detail = c.mapping(c.mapping(c.sequence(show["resource_changes"])[0])["change"])
        detail["after_sensitive"] = sensitivity
        detail["after_unknown"] = {
            **mask,
            "id": True,
            "client_id": True,
            "signing_keys": True,
        }
        binary_test = B2BinarySemanticTests()
        field = binary_test.protobuf_field
        packed_values: dict[str, object] = dict(values)
        packed_values.update(
            {"id": Ellipsis, "client_id": Ellipsis, "signing_keys": Ellipsis}
        )
        change = (
            field(1, 1)
            + field(2, field(1, binary_test.packed(packed_values)))
            + field(4, field(1, field(1, b"encryption_key")))
        )
        binary = (
            field(1, 3)
            + field(14, c.TF_VERSION.encode())
            + field(25, 1)
            + field(26, 1)
            + field(21, b"2026-09-08T00:00:00Z")
            + field(28, b"provisioning_token")
            + field(
                3,
                field(8, b'provider["registry.terraform.io/auth0/auth0"]')
                + field(9, change)
                + field(13, b"auth0_client.synthetic")
                + field(10, b'{"_new_extra_shim":{}}'),
            )
            + field(
                13,
                field(1, b"local")
                + field(3, b"default")
                + field(
                    2,
                    field(1, binary_test.packed({"path": None, "workspace_dir": None})),
                ),
            )
        )
        for name, raw in c.mapping(show["variables"]).items():
            value = c.mapping(raw)["value"]
            # CLI values are saved before variable evaluation converts objects to maps.
            variable_type = (
                b'"string"'
                if name == "domain"
                else c.encode(
                    ["object", {key: "string" for key in c.mapping(value)}]
                ).removesuffix(b"\n")
                if value is not None
                else b'"dynamic"'
            )
            packed_input = binary_test.packed(
                None if value is None else [variable_type, value]
            )
            binary += field(
                2, field(1, name.encode()) + field(2, field(1, packed_input))
            )
        members, _, _, _ = binary_test.binary_model(case, "B")
        members["tfplan"] = binary
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
            for name, content in members.items():
                archive.writestr(name, content)
        plan_bytes = stream.getvalue()

        def put(path: Path, data: bytes) -> None:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_private(path, data)

        inputs = evidence / case / "inputs"
        outputs = evidence / case / "outputs"
        for name, data in (
            (
                "synthetic-inputs.json",
                c.encode({key: value for key, value in channels.items()}),
            ),
            ("server.pem", b"public-server"),
            ("ca.pem", b"public-ca"),
            (
                "b2-configuration.json",
                c.encode(
                    c.mapping(c.mapping(show["variables"])["b2_encryption_config"])[
                        "value"
                    ]
                ),
            ),
            ("endpoint.json", c.encode({"ip": "127.0.0.1", "port": 12345})),
        ):
            put(inputs / name, data)
        (inputs / "checkpoints").mkdir(mode=0o700)
        entries: list[c.JSON] = []
        for path in sorted(inputs.rglob("*")):
            name = str(path.relative_to(inputs))
            producer, classification = input_role(name, case)
            directory = path.is_dir()
            entries.append(
                {
                    "path": name,
                    "sha256": None if directory else c.sha256(path.read_bytes()),
                    "type": "directory" if directory else "file",
                    "bytes": 0 if directory else path.stat().st_size,
                    "producer": producer,
                    "checkpoint_id": None,
                    "class": classification,
                }
            )
        registry: c.Record = {"schema": "b2_input_registry_v1", "entries": entries}
        binding = dict(c.mapping(B2ResultTests().stage(case, "B")["input_binding"]))
        binding.update(
            {
                "source_hashes": hashes,
                "fixture_sha256": hashes[c.B2_FIXTURES[0]],
                "lock_sha256": hashes[c.B2_FIXTURES[1]],
                "configuration_sha256": c.sha256(
                    (inputs / "b2-configuration.json").read_bytes()
                ),
                "regular_inputs_manifest_sha256": c.sha256(c.encode(registry)),
            }
        )
        put(
            inputs / "checkpoints" / (case + "_B_08") / "input-binding.json",
            c.encode(binding),
        )
        records = {
            case + "_B_" + number: B2CheckpointTests().checkpoint(case + "_B_" + number)
            for number in ("05", "06", "07")
        }
        show_record = records[case + "_B_07"]
        plan: c.Record = {
            "path": "b2-b-bootstrap.tfplan",
            "sha256": c.sha256(plan_bytes),
            "bytes": len(plan_bytes),
            "state": records[case + "_B_06"]["ending_state"],
            "input_binding": binding,
            "service": show_record["service_after"],
            "consumed": False,
            "plan_checkpoint_ref": "checkpoints/" + case + "_B_06/manifest.json",
            "show_checkpoint_ref": "checkpoints/" + case + "_B_07/manifest.json",
            "show_sha256": c.sha256(c.encode(show)),
        }
        files: dict[str, bytes] = {
            **{
                "work/" + Path(name).name: (source / name).read_bytes()
                for name in c.B2_FIXTURES
            },
            "work/b2-b-bootstrap.tfplan": plan_bytes,
            "capture/B/schema.stdout": c.encode(
                {
                    "format_version": "1.0",
                    "provider_schemas": {
                        c.PROVIDER: {"resource_schemas": {"auth0_client": client}}
                    },
                }
            ),
            "capture/B/show_plan.stdout": c.encode(show),
            "b2/" + case + "_B_07.json": c.encode(
                {
                    "checkpoint_id": case + "_B_07",
                    "registry": registry,
                    "input_binding": binding,
                    "ending_state": show_record["ending_state"],
                    "service_after": show_record["service_after"],
                    "plans": {"B": plan},
                }
            ),
        }
        for name, data in files.items():
            put(outputs / name, data)
        manifest_hashes: c.Record = {}
        for identity, record in records.items():
            artifacts: list[c.JSON] = []
            for name, data in files.items():
                copied = evidence / "checkpoints" / identity / "outputs" / name
                put(copied, data)
                artifacts.append(
                    {
                        "logical_class": "admission_original",
                        "expected": True,
                        "exists": True,
                        "bytes": len(data),
                        "sha256": c.sha256(data),
                        "format": "ZIP" if name.endswith(".tfplan") else "JSON",
                        "check": "clear",
                        "completeness": "complete",
                        "original_path": case + "/outputs/" + name,
                        "copy_path": str(copied.relative_to(evidence)),
                        "copy_sha256": c.sha256(data),
                        "mirror_target": None,
                        "mirror_target_sha256": None,
                    }
                )
            record.update(
                {
                    "source_hashes": hashes,
                    "fixture_hashes": {name: hashes[name] for name in c.B2_FIXTURES},
                    "input_binding": binding,
                    "artifacts": artifacts,
                }
            )
            data = c.encode(c.validate_checkpoint(record, suite=c.B2_SUITE_CONTRACT))
            put(evidence / "checkpoints" / identity / "manifest.json", data)
            manifest_hashes[identity] = c.sha256(data)
        return records, manifest_hashes, registry, channels

    def test_all_five_bootstrap_admissions_use_real_binary_json_and_sealed_files(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_verify_plan_admission

        source = Path(__file__).resolve().parents[1]
        for case in c.B2_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                records, hashes, registry, channels = self.originals(root, case)
                plan = b2_verify_plan_admission(
                    root,
                    source,
                    case + "_B_08",
                    records,
                    hashes,
                    registry,
                    c.source_inventory(source, c.B2_SUITE_CONTRACT),
                    channels,
                )
                self.assertIs(plan["consumed"], True)
                self.assertEqual(plan["path"], "b2-b-bootstrap.tfplan")

    def test_all_read_stage_admissions_bind_original_plan_state_and_seals(self) -> None:
        import contract as c
        from run_proof import b2_verify_plan_admission

        source = Path(__file__).resolve().parents[1]
        for case in c.B2_CASES:
            for stage in c.B2_STAGES[case][1:]:
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    records, hashes, registry, channels = self.read_originals(
                        root, case, stage
                    )
                    plan = b2_verify_plan_admission(
                        root,
                        source,
                        case + "_" + stage + "_03",
                        records,
                        hashes,
                        registry,
                        c.source_inventory(source, c.B2_SUITE_CONTRACT),
                        channels,
                    )
                    self.assertIs(plan["consumed"], True)
                    self.assertEqual(plan["path"], c.B2_PLAN_FILES[stage])

    def test_noop_requires_sdk_prior_private_payload_in_saved_plan(self) -> None:
        # SDK v2.40.1 grpc_provider.go PlanResourceChange preserves PriorPrivate
        # for no diff; Terraform 1.15.9 serializes those nonempty bytes in field 10.
        import contract as c
        from run_proof import b2_verify_plan_admission

        source = Path(__file__).resolve().parents[1]
        for case in c.B2_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                records, hashes, registry, channels = self.read_originals(
                    root,
                    case,
                    "N",
                    omit_private=True,
                )
                with self.assertRaisesRegex(c.Invalid, "b2_binary_missing_private"):
                    b2_verify_plan_admission(
                        root,
                        source,
                        case + "_N_03",
                        records,
                        hashes,
                        registry,
                        c.source_inventory(source, c.B2_SUITE_CONTRACT),
                        channels,
                    )

    def test_changed_or_missing_sealed_inputs_and_originals_block_admission(
        self,
    ) -> None:
        """G17AD parent admission rejects changed physical originals."""
        import contract as c
        from run_proof import b2_verify_plan_admission

        source = Path(__file__).resolve().parents[1]
        mutations = (
            "manifest",
            "manifest_mode",
            "manifest_hash",
            "memory",
            "missing_seal",
            "snapshot",
            "snapshot_mode",
            "live_plan",
            "live_show",
            "live_schema",
            "missing_plan",
            "extra_input",
            "changed_input",
            "input_binding",
            "registry",
            "source",
            "channel",
            "wrong_command",
        )
        for mutation in mutations:
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder)
                records, hashes, registry, channels = self.originals(root, "B2H")
                source_hashes = c.source_inventory(source, c.B2_SUITE_CONTRACT)
                paths = {
                    "manifest": "checkpoints/B2H_B_07/manifest.json",
                    "snapshot": "checkpoints/B2H_B_07/outputs/work/b2-b-bootstrap.tfplan",
                    "live_plan": "B2H/outputs/work/b2-b-bootstrap.tfplan",
                    "live_show": "B2H/outputs/capture/B/show_plan.stdout",
                    "live_schema": "B2H/outputs/capture/B/schema.stdout",
                    "changed_input": "B2H/inputs/server.pem",
                    "input_binding": "B2H/inputs/checkpoints/B2H_B_08/input-binding.json",
                }
                checkpoint = "B2H_B_08"
                if mutation in paths:
                    path = root / paths[mutation]
                    path.write_bytes(path.read_bytes() + b" ")
                elif mutation.endswith("_mode"):
                    (root / paths[mutation.removesuffix("_mode")]).chmod(0o640)
                elif mutation == "manifest_hash":
                    hashes["B2H_B_07"] = "0" * 64
                elif mutation == "memory":
                    records["B2H_B_07"]["bundle_manifest_sha256"] = "0" * 64
                elif mutation == "missing_seal":
                    del records["B2H_B_06"]
                elif mutation == "missing_plan":
                    (
                        root / "checkpoints/B2H_B_06/outputs/work/b2-b-bootstrap.tfplan"
                    ).unlink()
                elif mutation == "extra_input":
                    (root / "B2H/inputs/extra").mkdir(mode=0o700)
                elif mutation == "registry":
                    c.sequence(registry["entries"]).pop()
                elif mutation == "source":
                    source_hashes["worker.py"] = "0" * 64
                elif mutation == "channel":
                    channels["HE"] = "gmi_HE_" + "z" * 48
                else:
                    checkpoint = "B2H_B_07"
                with self.assertRaises(c.Invalid):
                    b2_verify_plan_admission(
                        root,
                        source,
                        checkpoint,
                        records,
                        hashes,
                        registry,
                        source_hashes,
                        channels,
                    )


class B2WorkerParentFlowTests(unittest.TestCase):
    """Use real worker, admission, capture and sealing with OS/engine doubles."""

    def exercise(
        self,
        case: str,
        *,
        failing: bool = False,
        invalid_bootstrap: bool = False,
        pending_exit: bool = False,
        pending_stage: str = "N",
        update_fault: str | None = None,
        output_fault: str | None = None,
        pre_admission_stop: bool = False,
        model: dict[str, Any] | None = None,
    ) -> None:
        import queue
        from contextlib import ExitStack
        from types import FrameType
        from unittest.mock import MagicMock, patch

        from test_artifact_scan import B2ConfiguredRemovalStateTests, B2StateTests

        import contract as c
        import isolation as iso
        import run_proof as runner
        import worker
        from synthetic_api import B2API, b2_configuration, b2u_configuration

        is_b2u = case in c.B2U_CASES
        suite = c.B2U_SUITE_CONTRACT if is_b2u else c.B2_SUITE_CONTRACT
        key_cases = c.B2U_CASES if is_b2u else c.B2_CASES
        c.choice(case, key_cases)
        key_stages = c.B2U_STAGES if is_b2u else c.B2_STAGES[case]
        key_commands = c.B2U_COMMANDS if is_b2u else c.B2_COMMANDS
        key_command = c.b2u_command if is_b2u else c.b2_command
        key_plans = c.B2U_PLAN_FILES if is_b2u else c.B2_PLAN_FILES
        key_group = "B2U" if is_b2u else "B2"
        state_fixture = B2ConfiguredRemovalStateTests() if is_b2u else B2StateTests()
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as test_folder:
            root = Path(test_folder)
            evidence = root / "evidence"
            assert update_fault in (None, "after_nullable", "after_typed")
            assert update_fault is None or is_b2u
            assert output_fault in (
                None,
                "missing_hazard",
                "unexpected_hazard",
                "secret",
            )
            assert output_fault is None or case == "B2UH"
            assert not pre_admission_stop or case == "B2UP"
            assert (
                sum(
                    (
                        failing,
                        invalid_bootstrap,
                        pending_exit,
                        update_fault is not None,
                        output_fault is not None,
                        pre_admission_stop,
                    )
                )
                <= 1
            )
            failing = failing or update_fault is not None or output_fault is not None
            assert not invalid_bootstrap or case == "B2M"
            assert pending_stage in key_stages and pending_stage != "B"
            last = (
                case + "0"
                if pre_admission_stop
                else case + ("_B_08" if output_fault == "missing_hazard" else "_B_05")
                if output_fault is not None
                else case + "_" + pending_stage + "_05"
                if pending_exit
                else case + "_B_07"
                if invalid_bootstrap
                else case
                + (
                    "_U_03"
                    if update_fault is not None
                    else "_U_01"
                    if is_b2u
                    else "_R_01"
                )
                if failing
                else case + "_" + key_stages[-1] + "_05"
            )
            stop_code = (
                "unit_pre_admission"
                if pre_admission_stop
                else "unowned_trace_event"
                if pending_exit
                else "b2_bootstrap_configuration_value"
                if invalid_bootstrap
                else "b2_encryption_field_value"
                if output_fault == "missing_hazard"
                else "b2u_unexpected_output_secret"
                if output_fault is not None
                else "b2_command_exit"
            )
            inputs = evidence / case / "inputs"
            outputs = evidence / case / "outputs"
            inputs.mkdir(parents=True, mode=0o700)
            for name in ("work", "capture", "journals", "tmp", "shm"):
                (outputs / name).mkdir(parents=True, mode=0o700)
            channels = state_fixture.channels(case)
            if is_b2u:
                for channel in ("T", "G"):
                    channels[channel] = (
                        "gmi_"
                        + channel
                        + "_"
                        + c.sha256((case + channel).encode())[:48]
                    )
            cache: dict[str, dict[str, bytes]] = {}
            if is_b2u:
                cache = B2ConfiguredRemovalParentTests().flow_cache(root, case)
            else:
                fixture = B2ParentAdmissionTests()
                for stage in key_stages:
                    folder = root / ("fixture-" + stage)
                    if stage == "B":
                        fixture.originals(folder, case)
                    else:
                        fixture.read_originals(folder, case, stage)
                    cache[stage] = {
                        path.relative_to(
                            folder / case / "outputs"
                        ).as_posix(): path.read_bytes()
                        for path in (folder / case / "outputs").rglob("*")
                        if path.is_file()
                    }
            hashes = c.source_inventory(source, suite)
            event_read, event_write = os.pipe()
            fault_read, fault_write = os.pipe()
            reply: queue.Queue[c.Record] = queue.Queue()
            errors: list[BaseException] = []
            captures: list[iso.Capture] = []

            def capture_fixture(*args: Any, **kwargs: Any) -> iso.Capture:
                capture = iso.Capture(*args, **kwargs)
                captures.append(capture)
                return capture

            state: dict[str, Any] = {}
            journals: dict[str, iso.Journal] = {}
            worker_required: set[str] = set()
            done = threading.Event()

            class PrefixComplete(BaseException):
                pass

            class WorkerStopped(BaseException):
                pass

            case_root = evidence / case

            class Instance:
                evidence = case_root
                namespace_pid = 123
                status_fd = -1
                event_fd = event_read
                fault_fd = fault_read
                process = MagicMock()
                process.poll.return_value = None

                def __init__(self) -> None:
                    self.configuration: c.Record = {}

                def census(self) -> None:
                    pass

                def terminate(self) -> c.Record:
                    # This fixture owns a worker thread and pipes, no OS child.
                    worker_thread.join(5)
                    assert done.is_set() and not worker_thread.is_alive()
                    self.process.poll.return_value = 2
                    return {
                        "all_owned_dead": True,
                        "reap_complete": True,
                        "namespace_identified": True,
                    }

                def close_pipes(self) -> None:
                    # The fixture's outer finally owns these exact read fds.
                    assert done.is_set()

                def send(self, value: c.Record) -> None:
                    # Stop at the sealed initial boundary before releasing B01.
                    reply.put(
                        {"abort": True}
                        if pre_admission_stop and value.get("sealed") == last
                        else value
                    )
                    if value.get("sealed") == last or value.get("blocked") == last:
                        raise PrefixComplete()

            instance = Instance()
            budget = MagicMock()
            budget.counts = c.counters(False)
            budget.current = {"checkpoint_admissions": []}
            budget.observe.return_value = True

            def worker_packet() -> c.Record:
                result = reply.get(timeout=20)
                if result.get("abort"):
                    raise WorkerStopped()
                return result

            original_relative = Path.relative_to
            original_is_relative = Path.is_relative_to

            def relative(path: Path, *other: Any, **kwargs: Any) -> Path:
                return original_relative(
                    path,
                    *[
                        (inputs if str(item) == "/evidence/inputs" else item)
                        for item in other
                    ],
                    **kwargs,
                )

            def is_relative(path: Path, *other: Any) -> bool:
                return original_is_relative(
                    path,
                    *[
                        (inputs if str(item) == "/evidence/inputs" else item)
                        for item in other
                    ],
                )

            original_write = iso.write_private

            def fixed_path(value: str) -> Path:
                return source / "cases" if str(value) == "/proof/cases" else Path(value)

            def engine(
                config: c.Record,
                command: str,
                environment: dict[str, str],
                stdout: int,
                stderr: int,
            ) -> int:
                from synthetic_api import (
                    CLIENT_PATH,
                    b2_create_request,
                    b2u_typed_request,
                )

                row = key_command(config["checkpoint_id"])
                if pending_exit and row.checkpoint == last:
                    return 321
                for step in (c.B2U_WINDOWS if is_b2u else c.B2_WINDOWS).get(
                    row.checkpoint, ()
                ):
                    creating = step == "CREATE"
                    method = (
                        "POST"
                        if creating
                        else "PATCH"
                        if step in ("NULLABLE", "TYPED")
                        else "GET"
                    )
                    target = "/api/v2/clients" if creating else CLIENT_PATH
                    body = (
                        c.encode(b2_create_request(api.configuration))
                        if creating
                        else c.encode({"encryption_key": None})
                        if step == "NULLABLE"
                        else c.encode(b2u_typed_request())
                        if step == "TYPED"
                        else b""
                    )
                    number = api.counts["received"] + 1
                    request_ref = "request-" + str(number)
                    connection = "connection-" + str(number)
                    api.counts["received"] += 1
                    api.counts["tls_connections"] += 1
                    api.journal.event("connection_accepted", connection=connection)
                    api.journal.event("tls_start", connection=connection)
                    api.journal.event("tls_end", connection=connection)
                    request = (
                        f"{method} {target} HTTP/1.1\r\nHost: 127.0.0.1:12345\r\nAuthorization: Bearer {channels['T']}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
                    ).encode() + body
                    original_write(
                        inputs / (request_ref + ".http"), request, producer="server"
                    )
                    api.journal.event(
                        "ingress_start", connection=connection, request=request_ref
                    )
                    status, response = api.handle(
                        method, target, body, connection, request_ref
                    )
                    raw = c.encode(response)
                    wire = (
                        f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\nContent-Length: {len(raw)}\r\n\r\n"
                    ).encode() + raw
                    response_path = inputs / ("response-" + str(number) + ".http")
                    original_write(response_path, wire, producer="server")
                    api.retain_observation(response_path, request_ref)
                    api.counts["completed"] += 1
                    api.journal.event(
                        "request_completed", connection=connection, request=request_ref
                    )
                    api.journal.event("connection_closed", connection=connection)
                    if row.checkpoint == last and (
                        update_fault == "after_nullable"
                        and step == "NULLABLE"
                        or update_fault == "after_typed"
                        and step == "TYPED"
                    ):
                        break
                data = b""
                if command == "version":
                    data = c.encode(
                        {"terraform_version": c.TF_VERSION, "platform": "linux_amd64"}
                    )
                elif command == "schema":
                    data = cache["B"]["capture/B/schema.stdout"]
                elif command == "plan":
                    original_write(
                        outputs / "work" / key_plans[row.stage],
                        cache[row.stage]["work/" + key_plans[row.stage]],
                    )
                elif command == "show_plan":
                    data = cache[row.stage][
                        "capture/" + row.stage + "/show_plan.stdout"
                    ]
                    if invalid_bootstrap:
                        invalid_show: Any = c.strict_json(data)
                        invalid_show["planned_values"]["root_module"]["resources"][0][
                            "values"
                        ]["name"] = "wrong-client"
                        invalid_show["resource_changes"][0]["change"]["after"][
                            "name"
                        ] = "wrong-client"
                        data = c.encode(invalid_show)
                elif command == "apply" and not (
                    update_fault is not None and row.checkpoint == last
                ):
                    candidate: Any = state_fixture.state(case, row.stage, 1)
                    if output_fault == "missing_hazard" and row.checkpoint == last:
                        # A complete, premature null omits the required B-stage HE.
                        # A public-map value belongs to a different closed enum.
                        B2ConfiguredRemovalStateTests().attributes(candidate)[
                            "encryption_key"
                        ] = None
                    current = outputs / "work/terraform.tfstate"
                    if current.exists():
                        before: Any = c.strict_json(current.read_bytes())
                        candidate["serial"] = before["serial"]
                        if candidate["resources"] != before["resources"]:
                            (outputs / "work/terraform.tfstate.backup").write_bytes(
                                current.read_bytes()
                            )
                            candidate["serial"] += (
                                2 if is_b2u and row.stage == "U" else 1
                            )
                            current.write_bytes(c.encode(candidate))
                    else:
                        original_write(current, c.encode(candidate))
                elif command == "show_state":
                    if row.stage == "B":
                        data = cache["N"]["capture/B/show_state.stdout"]
                    else:
                        plan: Any = c.strict_json(
                            cache[row.stage][
                                "capture/" + row.stage + "/show_plan.stdout"
                            ]
                        )
                        data = c.encode(
                            {
                                "format_version": "1.0",
                                "terraform_version": c.TF_VERSION,
                                "values": plan["planned_values"]
                                if is_b2u and row.stage == "U"
                                else plan["prior_state"]["values"],
                            }
                        )
                elif command == "output":
                    data = b"{}\n"
                if (
                    output_fault in ("unexpected_hazard", "secret")
                    and row.checkpoint == last
                ):
                    channel = "HE" if output_fault == "unexpected_hazard" else "G"
                    os.write(stderr, channels[channel].encode())
                os.write(stdout, data)
                return 321

            class Trace:
                def __init__(
                    self,
                    pid: int,
                    journal: iso.Journal,
                    port: int,
                    deadline: float,
                    path: Path,
                ) -> None:
                    self.pid = pid
                    self.journal = journal
                    self.path = path

                def run(self) -> tuple[int, c.Record]:
                    if pending_exit and self.journal.checkpoint == last:
                        original_write(
                            self.path,
                            c.encode({"all_tracees_reaped": False}),
                            producer="supervisor",
                        )
                        raise c.Invalid(stop_code)
                    exit_code = (
                        7
                        if failing
                        and output_fault is None
                        and self.journal.checkpoint == last
                        else key_command(self.journal.checkpoint).expected_exit
                    )
                    lifetime: c.Record = {
                        "all_tracees_reaped": True,
                        "plugin_connections": 0,
                        "peak_plugin_sockets": 0,
                        "exits": [
                            {
                                "process_ref": "process-321",
                                "exit": exit_code,
                                "signal": None,
                            }
                        ],
                        "execs": [],
                    }
                    original_write(self.path, c.encode(lifetime), producer="supervisor")
                    self.journal.event("process_reaped")
                    return exit_code, lifetime

            def worker_body() -> None:
                try:
                    worker.run_lifecycle_commands(
                        instance.configuration,
                        inputs,
                        outputs,
                        journals,
                        api,
                        channels,
                        [],
                        [],
                        worker_required,
                        {"provider_ran": False},
                    )
                except WorkerStopped:
                    pass
                except BaseException as exc:
                    errors.append(exc)
                    os.write(
                        fault_write,
                        c.encode(
                            {
                                "fault": stop_code
                                if pending_exit
                                else "unit_worker_failed"
                            }
                        ),
                    )
                    # Every control reports through the actual parent barrier.
                    if not (
                        (failing or invalid_bootstrap or pending_exit)
                        and isinstance(exc, (c.Failure, c.Invalid))
                        and str(exc) == stop_code
                    ):
                        raise
                finally:
                    for capture in captures:
                        try:
                            os.close(capture.write_fd)
                        except OSError:
                            pass
                        capture.thread.join(6)
                    if pending_exit:
                        state["interrupted_registry"] = iso.declared_registry()
                    done.set()
                    os.close(event_write)
                    os.close(fault_write)

            def install(frame: FrameType, event: str, arg: object) -> Any:
                if (
                    frame.f_code is not runner.main.__code__
                    or event != "line"
                    or "finalize_c5_failure" not in frame.f_locals
                ):
                    return install
                sys.settrace(None)
                if model is not None:
                    assert hashes == model["sources"]
                    # Python 3.13 exposes writable frame locals. Bind this
                    # controlled upstream invocation before any producer event.
                    frame.f_locals["run_id"] = model["current"]["run"]
                state.update(frame.f_locals)
                state["checkpoint_records"].update(
                    {
                        name: {}
                        for name in suite.checkpoint_ids[
                            : suite.checkpoint_ids.index(case + "0")
                        ]
                    }
                )
                state["created_names"].append(case)
                state["owned"].append(instance)
                instance.configuration = {
                    "case_id": case,
                    "run_id": state["run_id"],
                    "mode": "case",
                    "source_hashes": hashes,
                    "peer_port": None,
                    "fault": None,
                    "command_id": None,
                    "suite": suite.suite,
                    "evidence_profile": suite.profile,
                    "checkpoint_id": None,
                    "stage_id": None,
                    "b2u_selector" if is_b2u else "b2_selector": (
                        c.b2u_selector if is_b2u else c.b2_selector
                    )(case),
                }
                for owner in c.PRODUCERS:
                    journal = iso.Journal(
                        outputs / "journals" / (owner + ".jsonl"),
                        state["run_id"],
                        case,
                        owner,
                        "process-123",
                        event_write,
                        fault_write,
                        suite,
                    )
                    journals[owner] = journal
                    journal.ready()
                api.journal = journals["server"]
                api.journal.endpoint = "synthetic-endpoint"
                worker_thread.start()
                try:
                    state["drive"](instance)
                except c.Invalid as exc:
                    if pending_exit:
                        assert str(exc) == "unexpected_fault_disposition"
                        assert frame.f_locals["b2_primary_safe_code"] == stop_code
                        raise PrefixComplete() from exc
                    raise
                raise AssertionError("expected prefix boundary")

            base = LifecycleAPITests().fixture(inputs)
            api = B2API.__new__(B2API)
            api.__dict__.update(base.__dict__)
            api.inputs = inputs
            api.canaries = channels
            api.certificate = "public-server"
            api.ca_certificate = "public-ca"
            api.port = 12345
            api.configuration = (b2u_configuration if is_b2u else b2_configuration)(
                case,
                api.ca_certificate,
                channels,
            )
            api.response_observations = []
            if is_b2u:
                api._b2u_publication_failed = False
            worker_thread = threading.Thread(
                target=worker_body, name="offline-worker", daemon=False
            )
            with ExitStack() as stack:
                for name, value in (
                    ("_DECLARED_INPUTS", {}),
                    ("_INPUT_RECORDS", {}),
                    ("_INPUT_CHECKPOINT", None),
                ):
                    stack.enter_context(patch.object(iso, name, value))
                stack.enter_context(patch.object(iso, "_INPUT_SUITE", suite))
                stack.enter_context(patch.object(iso, "_INPUT_CASE", case))
                stack.enter_context(patch.object(Path, "relative_to", relative))
                stack.enter_context(patch.object(Path, "is_relative_to", is_relative))
                stack.enter_context(
                    patch.object(worker, "Path", side_effect=fixed_path)
                )
                stack.enter_context(
                    patch.object(worker, "packet", side_effect=worker_packet)
                )
                stack.enter_context(
                    patch.object(worker, "start_fixed_engine", side_effect=engine)
                )
                stack.enter_context(patch.object(worker, "PluginTracer", Trace))
                stack.enter_context(
                    patch.object(worker, "Capture", side_effect=capture_fixture)
                )
                for name, input_bytes, producer in (
                    (
                        "synthetic-inputs.json",
                        c.encode({key: marker for key, marker in channels.items()}),
                        "worker",
                    ),
                    ("server.pem", b"public-server", "server"),
                    ("ca.pem", b"public-ca", "server"),
                ):
                    original_write(inputs / name, input_bytes, producer=producer)
                original_write(
                    inputs / "endpoint.json",
                    c.encode(
                        {
                            "ip": "127.0.0.1",
                            "port": 12345,
                            "socket_inode": 1,
                            "owner_pid": 123,
                            "certificate_sha256": c.sha256(b"public-server"),
                        }
                    ),
                    producer="server",
                )
                for name in ("outer.stdout", "outer.stderr"):
                    original_write(instance.evidence / name, b"")
                stack.enter_context(patch.object(c, "check_environment"))
                stack.enter_context(
                    patch.object(
                        c, "validate_bundle", return_value=({}, c.QUALIFIED_BUNDLE_HASH)
                    )
                )
                stack.enter_context(
                    patch.object(
                        c, "parse_cli", return_value=(suite, root / "bundle", evidence)
                    )
                )
                stack.enter_context(
                    patch.object(c, "ledger_path", return_value=root / "unused-budget")
                )
                stack.enter_context(
                    patch.object(c, "BudgetLedger", return_value=budget)
                )
                stack.enter_context(patch.object(iso, "OwnedNamespace"))
                original_mkdir = Path.mkdir

                def admit_evidence(path: Path, *args: Any, **kwargs: Any) -> None:
                    if path == evidence:
                        return None
                    return original_mkdir(path, *args, **kwargs)

                stack.enter_context(patch.object(Path, "mkdir", admit_evidence))
                sys.settrace(install)
                try:
                    runner.main()
                except PrefixComplete:
                    pass
                finally:
                    sys.settrace(None)
                    if worker_thread.ident is not None:
                        reply.put({"abort": True})
                        worker_thread.join(25)
                    for journal in journals.values():
                        journal.output.close()
                    os.close(event_read)
                    os.close(fault_read)
                    budget.close()
            assert not worker_thread.is_alive(), "unit_thread_join"
            if failing or invalid_bootstrap or pending_exit:
                error_type = (
                    c.Invalid if invalid_bootstrap or pending_exit else c.Failure
                )
                assert len(errors) == 1 and isinstance(errors[0], error_type)
                assert str(errors[0]) == stop_code
            elif errors:
                raise errors[0]
            assert done.is_set()
            expected = [row for row in key_commands if row.case_id == case]
            expected = (
                []
                if pre_admission_stop
                else expected[
                    : next(
                        index
                        for index, row in enumerate(expected)
                        if row.checkpoint == last
                    )
                    + 1
                ]
            )
            if pre_admission_stop:
                assert not captures and not errors
                budget.admit_command.assert_not_called()
                assert api.step == 0 and api.counts["effects"] == 0
            assert [call.args for call in budget.admit_command.call_args_list] == [
                (case, row.checkpoint) for row in expected
            ]
            identities = [
                case + "0",
                *(
                    row.checkpoint
                    for row in expected
                    if not pending_exit or row.checkpoint != last
                ),
            ]
            assert [
                key for key in state["checkpoint_records"] if key.startswith(case)
            ] == identities
            assert set(state["b2_admitted_plans"]) == {
                row.checkpoint for row in expected if row.command == "apply"
            }
            assert all(
                plan["consumed"] is True for plan in state["b2_admitted_plans"].values()
            )
            for identity in identities:
                manifest = evidence / "checkpoints" / identity / "manifest.json"
                document = c.validate_checkpoint(
                    c.strict_json(manifest.read_bytes()), suite=suite
                )
                assert (
                    c.sha256(manifest.read_bytes())
                    == state["checkpoint_hashes"][identity]
                )
                if invalid_bootstrap and identity == last:
                    assert document["sealed"] is False
                    assert document["validity"] == document["proof_result"] == "invalid"
                    assert document["operation_result"] == "blocked"
                    assert document["completion_state"] == "stopped"
                    assert document["primary_safe_code"] == stop_code
                    finding_manifest = c.validate_b2_finding_manifest(
                        c.strict_json((manifest.parent / "findings.json").read_bytes())
                    )
                    assert finding_manifest["complete"] is False
                    assert finding_manifest["findings"] == []
                    continue
                assert document["sealed"] is True
                assert document["validity"] == "valid"
                assert document["operation_result"] == (
                    "unexpected" if failing and identity == last else "expected"
                )
                if case in ("B2S", "B2H", "B2UH"):
                    assert (
                        document["omission"] == "fail"
                        and document["admissibility"] == "forbidden"
                    )
                if failing and identity == last:
                    assert (
                        document["proof_result"] == "valid_fail"
                        and document["primary_safe_code"] == stop_code
                    )
                    assert document["completion_state"] == "stopped"
                else:
                    assert document["completion_state"] == "complete"
            if update_fault is not None:
                partial = state["checkpoint_records"][last]
                revision = 2 if update_fault == "after_nullable" else 3
                assert (api.counts["received"], api.counts["effects"]) == (
                    revision + 3,
                    revision,
                )
                assert c.mapping(partial["counts"])["received"] == revision - 1
                assert c.mapping(partial["counts"])["effects"] == revision - 1
                assert len(c.sequence(partial["response_observations"])) == revision - 1
                assert c.mapping(partial["service_before"])["revision"] == 1
                assert c.mapping(partial["service_after"])["revision"] == revision
                assert (
                    c.mapping(partial["starting_state"])["state_sha256"]
                    == c.mapping(partial["ending_state"])["state_sha256"]
                )
                assert (
                    c.mapping(partial["starting_state"])["backup_sha256"]
                    == c.mapping(partial["ending_state"])["backup_sha256"]
                )
                assert not (inputs / "response-7.http").exists()
                receipts = [
                    c.validate_b2u_effect(
                        c.strict_json((inputs / f"effect-{number}.json").read_bytes())
                    )
                    for number in range(1, revision + 1)
                ]
                assert [receipt["revision"] for receipt in receipts] == list(
                    range(1, revision + 1)
                )
                assert c.mapping(receipts[-1]["after"])["encryption_key"] is None
                assert receipts[-1]["semantic_change"] is (revision == 2)
            findings = [
                c.mapping(finding)
                for path in (evidence / "checkpoints").glob(case + "*/findings.json")
                for finding in c.sequence(
                    c.mapping(c.strict_json(path.read_bytes()))["findings"]
                )
            ]
            assert {finding["channel"] for finding in findings} == (
                {"HE", "G"}
                if output_fault == "secret"
                else {"HS"}
                if case == "B2S"
                else {"HE"}
                if case in ("B2H", "B2UH")
                else set()
            )
            if output_fault in ("unexpected_hazard", "secret"):
                unexpected_findings = [
                    finding for finding in findings if finding["expected"] is False
                ]
                assert len(unexpected_findings) == 4
                assert {finding["artifact_ref"] for finding in unexpected_findings} == {
                    case + "/outputs/capture/B/schema.stderr",
                    "checkpoints/" + last + "/outputs/capture/B/schema.stderr",
                }
                assert all(
                    finding["channel"]
                    == ("HE" if output_fault == "unexpected_hazard" else "G")
                    and finding["disposition"]
                    == (
                        "unexpected_hazard"
                        if output_fault == "unexpected_hazard"
                        else "forbidden_secret"
                    )
                    and finding["origin"] == "unexpected"
                    and finding["origin_ref"] is None
                    for finding in unexpected_findings
                )
                assert any(
                    finding["expected"] is True and finding["channel"] == "HE"
                    for finding in findings
                )
            elif update_fault is not None and case == "B2UH":
                unexpected_findings = [
                    finding for finding in findings if finding["expected"] is False
                ]
                assert len(unexpected_findings) == 4
                assert {finding["artifact_ref"] for finding in unexpected_findings} == {
                    case + "/outputs/work/terraform.tfstate",
                    "checkpoints/" + last + "/outputs/work/terraform.tfstate",
                }
                assert all(
                    finding["channel"] == "HE"
                    and finding["disposition"] == "unexpected_hazard"
                    and finding["origin"] == "unexpected"
                    and finding["origin_ref"] is None
                    and finding["container_member"] is None
                    and str(finding["location"]).endswith(
                        "|field:/resources/0/instances/0/attributes/encryption_key/cert"
                    )
                    for finding in unexpected_findings
                )
            else:
                assert all(finding["expected"] is True for finding in findings)
            if model is not None:
                import shutil

                if pending_exit:
                    assert last not in state["checkpoint_records"]
                    assert last not in state["checkpoint_hashes"]
                    assert (
                        outputs / "capture" / pending_stage / "output.stdout"
                    ).read_bytes() == b""
                    assert errors and str(errors[0]) == stop_code
                else:
                    assert state["checkpoint_records"][last]["completion_state"] == (
                        "stopped" if failing or invalid_bootstrap else "complete"
                    )
                destination = cast(Path, model["evidence"])
                model_root = cast(Path, model["root"]).resolve(strict=True)
                assert destination.resolve(strict=True).is_relative_to(model_root)
                # Only replace this test's modeled case with the actual sealed
                # worker/parent originals. Never edit those originals in transit.
                replaced = [
                    destination / case,
                    *(
                        destination / "checkpoints" / identity
                        for identity in identities
                    ),
                ]
                for path in replaced:
                    assert path.resolve(strict=True).is_relative_to(model_root)
                    shutil.rmtree(path)
                shutil.copytree(evidence / case, destination / case)
                copied_files: dict[str, str] = {}
                for path in (evidence / case).rglob("*"):
                    if path.is_file():
                        name = path.relative_to(evidence).as_posix()
                        copied_files[name] = c.sha256(path.read_bytes())
                        assert (
                            c.sha256((destination / name).read_bytes())
                            == copied_files[name]
                        )
                for identity in identities:
                    source_checkpoint = evidence / "checkpoints" / identity
                    target_checkpoint = destination / "checkpoints" / identity
                    shutil.copytree(source_checkpoint, target_checkpoint)
                    for path in source_checkpoint.rglob("*"):
                        if path.is_file():
                            name = path.relative_to(evidence).as_posix()
                            copied_files[name] = c.sha256(path.read_bytes())
                            assert (
                                c.sha256((destination / name).read_bytes())
                                == copied_files[name]
                            )
                    actual_record = state["checkpoint_records"][identity]
                    assert actual_record["run_id"] == model["current"]["run"]
                    model["records"][identity] = actual_record
                    model["manifests"][identity] = state["checkpoint_hashes"][identity]
                registry_name = case + "-initial-registry.json"
                shutil.copy2(
                    evidence / "checkpoints" / registry_name,
                    destination / "checkpoints" / registry_name,
                )
                registry = (
                    state["interrupted_registry"]
                    if pending_exit
                    else c.strict_json(
                        (
                            evidence / "checkpoints" / last / "input-registry.json"
                        ).read_bytes()
                    )
                )
                original_write(
                    destination / case / "result.json",
                    c.encode(
                        {
                            "case_id": case,
                            "input_registry": registry,
                            "required_artifacts": [
                                cast(c.JSON, name) for name in sorted(worker_required)
                            ],
                        }
                    ),
                )
                outer_lifetime = c.encode(
                    {
                        "all_owned_dead": True,
                        "reap_complete": True,
                        "namespace_identified": True,
                    }
                )
                if pending_exit:
                    assert (
                        destination / case / "outer-lifetime.json"
                    ).read_bytes() == outer_lifetime
                else:
                    original_write(
                        destination / case / "outer-lifetime.json", outer_lifetime
                    )
                # OS tracing is a controlled double. Charge its actual zero
                # plugin observations, rather than the generic model's one.
                for admission in model["admissions"]:
                    if admission["case_id"] != case:
                        continue
                    checkpoint = admission["checkpoint_id"]
                    if pending_exit and checkpoint == last:
                        assert admission["command_id"] == "output"
                        admission.update(
                            {
                                "status": "admitted",
                                "actual_exit": None,
                                "manifest_sha256": None,
                            }
                        )
                        for field in c.BUDGET_FIELDS:
                            amount = admission["observed"][field]
                            admission["observed"][field] = 0
                            model["observed"][field] -= amount
                            for owner in (key_group, case, case + "_" + pending_stage):
                                model["current"]["group_observed"][owner][field] -= (
                                    amount
                                )
                        continue
                    if checkpoint not in identities:
                        continue
                    record = model["records"][checkpoint]
                    admission["actual_exit"] = c.mapping(
                        c.sequence(record["commands"])[0]
                    )["actual"]
                    admission["manifest_sha256"] = model["manifests"][checkpoint]
                    owners = (
                        key_group,
                        case,
                        case + "_" + key_command(checkpoint).stage,
                    )
                    for field in c.BUDGET_FIELDS:
                        observed = (
                            sum(
                                c.mapping(call.args[0])["kind"] == "ipc_open"
                                and c.mapping(call.args[0])["checkpoint_id"]
                                == checkpoint
                                for call in budget.observe.call_args_list
                            )
                            if field == "plugin_connections"
                            else c.integer(c.mapping(record["counts"])[field])
                        )
                        delta = observed - admission["observed"][field]
                        admission["observed"][field] = observed
                        model["observed"][field] += delta
                        for owner in owners:
                            model["current"]["group_observed"][owner][field] += delta
                model.setdefault("upstream_original_hashes", {}).update(copied_files)
                if is_b2u:
                    model["channels_by_case"][case] = channels
                if failing or invalid_bootstrap or pending_exit or pre_admission_stop:
                    model["stop_code"] = stop_code
                    model["invalid_checkpoint"] = (
                        invalid_bootstrap or pre_admission_stop
                    )
                    model["pre_admission_stop"] = pre_admission_stop
                    model["pending_exit"] = pending_exit
                    prefix = suite.checkpoint_ids[
                        : suite.checkpoint_ids.index(last) + (0 if pending_exit else 1)
                    ]
                    future_cases = key_cases[key_cases.index(case) + 1 :]
                    removed_paths = [
                        destination / "checkpoints" / identity
                        for identity in list(model["records"])
                        if identity not in prefix
                    ] + [destination / name for name in future_cases]
                    for path in removed_paths:
                        assert path.resolve(strict=True).is_relative_to(model_root)
                        shutil.rmtree(path)
                    for name in future_cases:
                        path = (
                            destination
                            / "checkpoints"
                            / (name + "-initial-registry.json")
                        )
                        if is_b2u and not path.exists():
                            # This unstarted model has no born initial registry.
                            # An executed case or broken link must still fail.
                            assert name not in model["channels_by_case"]
                            assert not path.is_symlink()
                            assert path.parent.resolve(strict=True).is_relative_to(
                                model_root
                            )
                            continue
                        assert path.resolve(strict=True).is_relative_to(model_root)
                        path.unlink()
                    for identity in list(model["records"]):
                        if identity not in prefix:
                            del model["records"][identity]
                            del model["manifests"][identity]
                    for admission in list(model["admissions"]):
                        if (
                            admission["case_id"] not in key_cases
                            or admission["checkpoint_id"] in prefix
                            or pending_exit
                            and admission["checkpoint_id"] == last
                        ):
                            continue
                        row = key_command(admission["checkpoint_id"])
                        for field in c.BUDGET_FIELDS:
                            amount = admission["observed"][field]
                            model["observed"][field] -= amount
                            for owner in (
                                key_group,
                                row.case_id,
                                row.case_id + "_" + row.stage,
                            ):
                                model["current"]["group_observed"][owner][field] -= (
                                    amount
                                )
                        model["admissions"].remove(admission)
                    model["stopped_case"] = case
                    assert list(model["records"]) == list(prefix)

    def test_valid_normal_worker_parent_chain_first(self) -> None:
        self.exercise(case="B2M")

    def test_pending_exit_worker_parent_fixture_preserves_empty_original_first(
        self,
    ) -> None:
        self.exercise("B2M", pending_exit=True)

    def test_remaining_fixed_chains_preserve_actual_hazard_originals(self) -> None:
        for case in ("B2P", "B2S", "B2C", "B2H"):
            with self.subTest(case=case):
                self.exercise(case)

    def test_interrupted_chain_preserves_failed_checkpoint_and_unstarted_suffix(
        self,
    ) -> None:
        # G17AD permits only the exact expected exit; a later operation must not
        # be released after this valid negative checkpoint and blocked reply.
        for case in ("B2M", "B2S"):
            with self.subTest(case=case):
                self.exercise(case, failing=True)


class B2FailureRetentionTests(unittest.TestCase):
    """G17AD section 8.1 retains physical copies and failed inspection records."""

    def fixture(
        self, evidence: Path
    ) -> tuple[dict[str, contract.Record], contract.Record, dict[str, contract.Record]]:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        evidence.mkdir(mode=0o700)
        record = cast(c.Record, LifecycleSchemaTests().checkpoint())
        record["evidence_profile"] = c.B2_PROFILE
        record["source_hashes"] = {name: "0" * 64 for name in c.B2_SOURCES}
        artifact = c.mapping(c.sequence(record["artifacts"])[0])
        raw = b"locals { retained = true }\n"
        artifact.update(
            {"bytes": len(raw), "sha256": c.sha256(raw), "copy_sha256": c.sha256(raw)}
        )
        for name in ("LC/outputs/work/main.tf", "checkpoints/LC0/outputs/work/main.tf"):
            path = evidence / name
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            write_private(path, raw)
        c.validate_checkpoint(record, suite=c.B2_SUITE_CONTRACT)
        write_private(evidence / "checkpoints/LC0/manifest.json", c.encode(record))
        retained: dict[str, c.Record] = {}
        scanner = Scanner({}, retained_artifacts=retained)
        for name in (
            "LC/outputs/work/main.tf",
            "checkpoints/LC0/outputs/work/main.tf",
            "checkpoints/LC0/manifest.json",
        ):
            scanner.artifact(evidence / name)
        return {"LC0": record}, {"LC0": c.sha256(c.encode(record))}, retained

    def test_valid_physical_fixture_preserves_original_and_own_manifest_projection(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_retained_final_projection, c5_artifact_metadata

        with tempfile.TemporaryDirectory() as folder:
            evidence = Path(folder) / "evidence"
            records, hashes, retained = self.fixture(evidence)
            artifacts, ranges, refs, physical = b2_retained_final_projection(
                evidence,
                Path(folder) / "unused-bundle",
                retained,
                records,
                hashes,
                {"LC0": (1, 2)},
            )
            self.assertEqual(len(physical), 3)
            self.assertEqual(len(artifacts), 3)
            self.assertEqual(len(retained), 3)
            self.assertEqual(ranges, {"LC0": (1, 2)})
            self.assertEqual(refs, {})
            projected = c5_artifact_metadata(artifacts, ranges, hashes, b2=True)
            self.assertEqual(len(projected), 2)
            self.assertEqual(c.mapping(projected[-1])["logical_class"], "LC0_manifest")
            self.assertTrue(
                all(c.mapping(item)["completeness"] == "complete" for item in artifacts)
            )
            self.assertEqual(
                physical["LC/outputs/work/main.tf"],
                physical["checkpoints/LC0/outputs/work/main.tf"],
            )

    def test_hash_bound_unscanned_snapshot_remains_explicitly_incomplete(self) -> None:
        # G17AD 8.1 retains every original; the approved G17AE correction permits
        # incomplete manifest projection without claiming a canonical scan.
        import contract as c
        from run_proof import b2_retained_final_projection, c5_artifact_metadata

        with tempfile.TemporaryDirectory() as folder:
            evidence = Path(folder) / "evidence"
            records, hashes, retained = self.fixture(evidence)
            original = retained[(evidence / "LC/outputs/work/main.tf").as_posix()]
            retained = {(evidence / "LC/outputs/work/main.tf").as_posix(): original}
            artifacts, ranges, refs, physical = b2_retained_final_projection(
                evidence, Path(folder) / "unused-bundle", retained, records, hashes, {}
            )
            self.assertEqual(len(physical), 3)
            self.assertEqual(len(artifacts), 3)
            self.assertEqual(len(retained), 1)
            self.assertEqual(refs, {})
            self.assertEqual(ranges, {"LC0": (1, 2)})
            projected = c5_artifact_metadata(
                artifacts, ranges, hashes, b2=True, retained_failure=True
            )
            self.assertEqual(len(projected), 2)
            self.assertEqual(projected[0], original)
            manifest = c.mapping(projected[-1])
            self.assertEqual(manifest["logical_class"], "LC0_manifest")
            self.assertEqual(manifest["sha256"], hashes["LC0"])
            self.assertEqual(manifest["format"], "unparsed_original")
            self.assertEqual(manifest["check"], "invalid")
            self.assertEqual(manifest["completeness"], "incomplete")

    def test_failure_projection_keeps_bad_bindings_and_known_failures_visible(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_retained_final_projection, c5_artifact_metadata

        for mode in (
            "scanned_manifest",
            "match",
            "decode_failure",
            "changed_decode_failure",
            "copy_changed",
            "copy_missing",
            "manifest_changed",
            "manifest_missing",
            "unsealed",
        ):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                evidence = Path(folder) / "evidence"
                records, hashes, scanned = self.fixture(evidence)
                copy = evidence / "checkpoints/LC0/outputs/work/main.tf"
                manifest = evidence / "checkpoints/LC0/manifest.json"
                retained = {
                    (evidence / "LC/outputs/work/main.tf").as_posix(): scanned[
                        (evidence / "LC/outputs/work/main.tf").as_posix()
                    ]
                }
                known = None
                if mode == "scanned_manifest":
                    retained[manifest.as_posix()] = scanned[manifest.as_posix()]
                elif mode in ("match", "decode_failure", "changed_decode_failure"):
                    known = {
                        **scanned[copy.as_posix()],
                        "check": "match" if mode == "match" else "invalid",
                        "completeness": "incomplete",
                    }
                    retained[copy.as_posix()] = known
                if mode in ("copy_changed", "changed_decode_failure"):
                    copy.write_bytes(b"changed")
                elif mode == "copy_missing":
                    copy.unlink()
                elif mode == "manifest_changed":
                    manifest.write_bytes(b"{}")
                elif mode == "manifest_missing":
                    manifest.unlink()
                elif mode == "unsealed":
                    records["LC0"]["sealed"] = False
                artifacts, ranges, _, physical = b2_retained_final_projection(
                    evidence,
                    Path(folder) / "unused-bundle",
                    retained,
                    records,
                    hashes,
                    {},
                )
                bound = mode in ("scanned_manifest", "match", "decode_failure")
                self.assertEqual(bool(ranges), bound)
                if ranges and mode != "scanned_manifest":
                    with self.assertRaisesRegex(
                        c.Invalid, "c5_summary_manifest_binding"
                    ):
                        c5_artifact_metadata(artifacts, ranges, hashes, b2=True)
                with self.assertRaisesRegex(
                    c.Invalid, "artifact_projection_failure_profile"
                ):
                    c5_artifact_metadata(
                        artifacts, ranges, hashes, retained_failure=True
                    )
                projected = c5_artifact_metadata(
                    artifacts, ranges, hashes, b2=True, retained_failure=True
                )
                self.assertEqual(len(physical), 2 if mode.endswith("_missing") else 3)
                if bound:
                    projected_manifest = c.mapping(projected[-1])
                    self.assertEqual(projected_manifest["check"], "invalid")
                    self.assertEqual(projected_manifest["completeness"], "incomplete")
                    self.assertEqual(len(projected), 2 if known is None else 3)
                else:
                    self.assertEqual(projected, artifacts)
                if known is not None:
                    self.assertEqual(projected.count(known), 1)
                    self.assertEqual(artifacts.count(known), 1)

    def test_full_scale_unscanned_snapshots_fit_without_complete_claims(self) -> None:
        import contract as c
        from run_proof import b2_retained_final_projection, c5_artifact_metadata

        for model in B2PhysicalSettlementTests().physical_model():
            B2FinalizationFlowTests().prepare_originals(model, hazards=True, scale=True)
            evidence = model["evidence"]
            artifacts, ranges, refs, physical = b2_retained_final_projection(
                evidence, model["bundle"], {}, model["records"], model["manifests"], {}
            )
            self.assertEqual(len(ranges), 176)
            self.assertEqual(len(refs), 115)
            self.assertTrue(all(ref["complete"] is False for ref in refs.values()))
            self.assertGreaterEqual(len(physical), 11990)
            self.assertGreaterEqual(
                sum(stop - start for start, stop in ranges.values()), 9500
            )
            self.assertEqual(len(artifacts), len(physical))
            projected = c5_artifact_metadata(
                artifacts, ranges, model["manifests"], b2=True, retained_failure=True
            )
            self.assertLessEqual(len(projected), 4000)
            self.assertTrue(
                all(c.mapping(item)["check"] == "invalid" for item in projected)
            )
            self.assertTrue(
                all(
                    c.mapping(item)["completeness"] == "incomplete"
                    for item in projected
                )
            )
            self.assertEqual(physical, c.b2_final_inventory(evidence, model["bundle"]))

    def test_decode_failure_and_unscanned_suffix_survive_without_a_second_scan(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private
        from run_proof import b2_retained_final_projection, c5_artifact_metadata

        with tempfile.TemporaryDirectory() as folder:
            evidence = Path(folder) / "evidence"
            records, hashes, retained = self.fixture(evidence)
            marker = "gmi_HS_" + "a" * 48
            broken = evidence / "broken.json"
            write_private(broken, ('{"value":"' + marker + '"').encode("ascii"))
            write_private(evidence / "suffix.txt", b"not inspected")
            scanner = Scanner({"HS": marker}, retained_artifacts=retained)
            with self.assertRaises(c.Invalid):
                scanner.artifact(broken)
            before = dict(retained)
            artifacts, ranges, _, physical = b2_retained_final_projection(
                evidence,
                Path(folder) / "unused-bundle",
                retained,
                records,
                hashes,
                {"LC0": (1, 2)},
            )
            self.assertEqual(retained, before)
            self.assertEqual(scanner.matches, {"HS"})
            self.assertEqual(len(physical), 5)
            self.assertEqual(len(artifacts), 5)
            negative = [
                c.mapping(item)
                for item in c5_artifact_metadata(artifacts, ranges, hashes, b2=True)
                if c.mapping(item)["completeness"] == "incomplete"
            ]
            self.assertEqual(len(negative), 2)
            self.assertEqual({item["check"] for item in negative}, {"match", "invalid"})
            self.assertIn(
                c.sha256(broken.read_bytes()), {item["sha256"] for item in negative}
            )

    def test_final_manifest_is_counted_and_synced_inside_the_12000_file_ceiling(
        self,
    ) -> None:
        import contract as c
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            evidence = Path(folder) / "evidence"
            evidence.mkdir(mode=0o700)
            originals = evidence / "originals"
            originals.mkdir(mode=0o700)
            for index in range(11999):
                write_private(originals / (str(index) + ".txt"), b"x")
            write_private(evidence / "final-evidence.json", b"{}")
            physical = c.b2_final_inventory(
                evidence, Path(folder) / "unused-bundle", synchronize=True
            )
            self.assertEqual(len(physical), 11999)
            self.assertEqual(
                len([path for path in evidence.rglob("*") if path.is_file()]), 12000
            )
            write_private(originals / "extra.txt", b"x")
            with self.assertRaisesRegex(c.Invalid, "^b2_final_physical_limit$"):
                c.b2_final_inventory(evidence, Path(folder) / "unused-bundle")

    def test_real_parent_early_failure_retains_stopped_summary_and_quarantines(
        self,
    ) -> None:
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        import contract as c
        import isolation
        import run_proof as runner

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = B2BudgetTests().fixture(root)
            evidence = root / "evidence"
            hashes: c.Record = {name: "0" * 64 for name in c.B2_SOURCES}
            qualified = c.sha256((bundle / "bundle.json").read_bytes())
            with (
                patch.object(c, "check_environment"),
                patch.object(c, "QUALIFIED_BUNDLE_HASH", qualified),
                patch.object(c, "validate_bundle", return_value=({}, qualified)),
                patch.object(c, "source_inventory", return_value=hashes),
                patch.object(c, "ledger_path", return_value=path),
                patch.object(
                    c,
                    "parse_cli",
                    side_effect=[
                        (c.B2_SUITE_CONTRACT, bundle, evidence),
                        c.Invalid("unit_guard"),
                        c.Invalid("unit_guard"),
                    ],
                ),
                patch.object(
                    isolation,
                    "OwnedNamespace",
                    side_effect=c.Invalid("fixture_namespace_failure"),
                ) as native,
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(runner.main(), 2)
                self.assertEqual(native.call_count, 1)
            summary = c.validate_summary(
                c.strict_json((evidence / "summary.json").read_bytes()),
                c.B2_SUITE_CONTRACT,
            )
            terminal = c.validate_b2_terminal(
                c.strict_json((evidence / "terminal.json").read_bytes())
            )
            failure = c.mapping(c.strict_json((evidence / "failure.json").read_bytes()))
            current = c.mapping(
                c.sequence(c.mapping(c.strict_json(path.read_bytes()))["runs"])[0]
            )
            completion = c.validate_b2_external_completion(current["completion"])
            self.assertEqual(summary["completion_state"], "stopped")
            self.assertEqual(terminal["result"], "invalid")
            self.assertFalse((evidence / "run.json").exists())
            self.assertIsNone(terminal["run_sha256"])
            self.assertEqual(
                terminal["summary_sha256"],
                c.sha256((evidence / "summary.json").read_bytes()),
            )
            self.assertEqual(terminal["primary_safe_code"], "fixture_namespace_failure")
            self.assertEqual(
                completion["primary_safe_code"], "fixture_namespace_failure"
            )
            self.assertIsNotNone(completion["finalization_safe_code"])
            self.assertEqual(current["status"], "quarantined")
            self.assertEqual(current["reserved"], c.B2_SUITE_CONTRACT.limits)
            self.assertEqual(current["checkpoint_admissions"], [])
            self.assertIsNone(completion["observed"])
            self.assertEqual(completion["completion_kind"], "none")
            self.assertTrue(c.sequence(failure["finalization_failures"]))
            self.assertTrue(
                all(
                    c.mapping(item)["validity"] == "not_started"
                    for item in c.sequence(summary["b2_results"])
                )
            )
            manifest = c.mapping(
                c.strict_json((evidence / "final-evidence.json").read_bytes())
            )
            self.assertEqual(manifest["files"], c.b2_final_inventory(evidence, bundle))
            self.assertEqual(
                completion["final_manifest_sha256"],
                c.sha256((evidence / "final-evidence.json").read_bytes()),
            )
            with self.assertRaises(c.Invalid):
                c.BudgetLedger(path, c.B2_SUITE_CONTRACT)


class B2RunnerAssemblyTests(unittest.TestCase):
    # The first full graph assembly fixture precedes failure-matrix expansion.
    def test_real_parent_record_builder_accepts_one_complete_fixed_graph(
        self, *, b2u: bool = False
    ) -> None:
        from contextlib import redirect_stdout
        from io import StringIO
        from types import FrameType
        from unittest.mock import patch

        import contract as c
        import isolation
        import run_proof as runner

        class RecordsBuilt(BaseException):
            pass

        assert type(b2u) is bool
        suite = c.B2U_SUITE_CONTRACT if b2u else c.B2_SUITE_CONTRACT
        key_cases = c.B2U_CASES if b2u else c.B2_CASES
        basis = (B2ConfiguredRemovalRecordTests() if b2u else B2RunTests()).run_record()
        expected = (
            B2ConfiguredRemovalRecordTests() if b2u else B2SummaryTests()
        ).summary()
        hashes = c.mapping(basis["source_file_hashes"])
        budget = MagicMock()
        budget.counts = dict(c.mapping(c.mapping(expected["grant_status"])["observed"]))
        budget.current = {"checkpoint_admissions": []}
        budget.status_projection.return_value = expected["grant_status"]
        built: list[tuple[c.Record, c.Record]] = []

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evidence = root / "assembly-evidence"

            def install(frame: FrameType, event: str, arg: object) -> Any:
                if (
                    frame.f_code is not runner.main.__code__
                    or event != "line"
                    or "finalize_c5_failure" not in frame.f_locals
                ):
                    return install
                sys.settrace(None)
                state = frame.f_locals
                results = cast(dict[str, c.Record], state["results"])
                checkpoints = cast(dict[str, c.Record], state["checkpoint_records"])
                references = cast(dict[str, c.Record], state["b2_manifest_refs"])
                admissions = c.sequence(budget.current["checkpoint_admissions"])
                identity = c.sequence(basis["isolation_check_results"])[0]
                for raw in c.sequence(expected["cases"]):
                    value = c.mapping(raw)
                    case = c.string(value["id"])
                    observation = c.mapping(value["observation"])
                    results[case] = {
                        "provider_ran": c.mapping(value["request_counts"])["attempted"]
                        is None,
                        "counts": value["request_counts"],
                        "expected_exit": value["expected_exit"],
                        "actual_exit": value["actual_exit"],
                        "findings": value["safe_findings"],
                        "ledger_metadata": observation["ledger_metadata"],
                        "isolation": identity,
                        "required_artifacts": [],
                    }
                checkpoints["LC0"] = {"counts": c.counters(False), "commands": []}
                for raw in c.sequence(expected["lifecycle_checkpoints"]):
                    stage = c.mapping(raw)
                    rows = [
                        row for row in c.LIFECYCLE_COMMANDS if row.stage == stage["id"]
                    ]
                    for index, row in enumerate(rows):
                        checkpoints[row.checkpoint] = {
                            "counts": stage["request_counts"]
                            if index == 0
                            else c.counters(True),
                            "commands": [
                                {
                                    "expected": c.sequence(stage["expected_exit"])[
                                        index
                                    ],
                                    "actual": c.sequence(stage["actual_exit"])[index],
                                }
                            ],
                        }
                raw_result, raw_checkpoints, raw_admissions = (
                    C5RunnerTests().case_evidence("C5C")
                )
                compatibility = cast(c.Record, raw_result)
                compatibility.update({"isolation": identity, "required_artifacts": []})
                results["C5C"] = compatibility
                checkpoints.update(cast(dict[str, c.Record], raw_checkpoints))
                admissions.extend(cast(list[c.JSON], raw_admissions))
                for case in key_cases:
                    records, rows_b2, refs = (
                        B2ConfiguredRemovalParentTests()
                        if b2u
                        else B2CaseProjectionTests()
                    ).evidence(case)
                    checkpoints.update(records)
                    admissions.extend(rows_b2)
                    references.update(refs)
                    results[case] = {"isolation": identity, "required_artifacts": []}
                c.mapping(state["checkpoint_hashes"]).update(
                    {
                        name: c.sha256(c.encode(record))
                        for name, record in checkpoints.items()
                    }
                )
                cast(list[str], state["created_names"]).extend(suite.cases)
                cast(set[str], state["verified_names"]).update(suite.cases)
                for case in ("LC", "C5C", *key_cases):
                    inputs = evidence / case / "inputs"
                    inputs.mkdir(mode=0o700, parents=True)
                    isolation.write_private(
                        inputs / "endpoint.json", c.encode(basis["endpoint"])
                    )
                build = state["build_records"]
                run, summary = build(True)
                built.append((run, summary))
                for name, value in (("run", run), ("summary", summary)):
                    isolation.write_private(
                        evidence / (name + ".json"), c.encode(value)
                    )
                raise RecordsBuilt()

            self.assertIsNone(sys.gettrace())
            with (
                patch.object(c, "check_environment"),
                patch.object(
                    c, "validate_bundle", return_value=({}, c.QUALIFIED_BUNDLE_HASH)
                ),
                patch.object(c, "source_inventory", return_value=hashes),
                patch.object(
                    c, "parse_cli", return_value=(suite, root / "bundle", evidence)
                ),
                patch.object(c, "ledger_path", return_value=root / "unused-budget"),
                patch.object(c, "BudgetLedger", return_value=budget),
                patch.object(isolation, "OwnedNamespace") as native,
                redirect_stdout(StringIO()),
            ):
                sys.settrace(install)
                try:
                    with self.assertRaises(RecordsBuilt):
                        runner.main()
                finally:
                    sys.settrace(None)
                native.assert_not_called()
            self.assertEqual(len(built), 1)
            run, summary = built[0]
            (c.validate_b2u_record_sizes if b2u else c.validate_b2_record_sizes)(
                run, summary
            )
            self.assertEqual(
                c.mapping(summary["totals"])["request_counts"],
                c.mapping(expected["totals"])["request_counts"],
            )
            self.assertEqual(summary["proof_completion"], "complete")
            self.assertEqual(summary["operation_admissibility"], "exclusions_required")
            self.assertEqual(
                len(c.sequence(summary["finding_manifest_refs"])), 50 if b2u else 110
            )
            for name, validator in (
                ("run", c.validate_run),
                ("summary", c.validate_summary),
            ):
                validator(
                    c.strict_json((evidence / (name + ".json")).read_bytes()), suite
                )


class B2PhysicalSettlementTests(unittest.TestCase):
    def test_final_inventory_accepts_exact_tfdata_mirror_layout(self) -> None:
        import os
        from unittest.mock import patch

        import contract as c

        # G17AD Section 7 fixes TF_DATA_DIR=/evidence/outputs/tfdata.
        # The first native original confirms this exact authenticated mirror link.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evidence, bundle = root / "evidence", root / "bundle"
            evidence.mkdir(mode=0o700)
            target = bundle / c.MIRROR
            target.mkdir(parents=True, mode=0o700)
            executable = target / "terraform-provider-auth0_v1.56.0"
            executable.write_bytes(b"unit authenticated provider")
            executable.chmod(0o400)
            relative = "Q2/outputs/tfdata/providers/" + c.MIRROR.removeprefix("mirror/")
            link = evidence / relative
            current = evidence
            for component in Path(relative).parts[:-1]:
                current /= component
                current.mkdir(mode=0o700)
            os.symlink("/toolchain/" + c.MIRROR, link, target_is_directory=True)
            expected_hash = c.sha256(executable.read_bytes())
            with patch.dict(
                c.EXECUTABLE_HASHES,
                {c.MIRROR + "/" + executable.name: expected_hash},
            ):
                self.assertEqual(c.b2_final_inventory(evidence, bundle), {})
                for invalid_relative in (
                    relative.replace("/tfdata/", "/work/.terraform/"),
                    relative.replace("Q2/", "Q3/", 1),
                    "nested/" + relative,
                ):
                    with self.subTest(invalid_relative=invalid_relative):
                        invalid_link = evidence / invalid_relative
                        current = evidence
                        for component in Path(invalid_relative).parts[:-1]:
                            current /= component
                            current.mkdir(mode=0o700, exist_ok=True)
                        os.symlink("/toolchain/" + c.MIRROR, invalid_link)
                        with self.assertRaisesRegex(c.Invalid, "b2_final_mirror_link"):
                            c.b2_final_inventory(evidence, bundle)
                        invalid_link.unlink()
                link.unlink()
                os.symlink("/toolchain/" + c.MIRROR + "/", link)
                with self.assertRaisesRegex(c.Invalid, "b2_final_mirror_link"):
                    c.b2_final_inventory(evidence, bundle)
                link.unlink()
                os.symlink("/toolchain/" + c.MIRROR, link)
                executable.chmod(0o600)
                with self.assertRaisesRegex(c.Invalid, "b2_final_mirror_mutable"):
                    c.b2_final_inventory(evidence, bundle)
                executable.chmod(0o400)
                with (
                    patch.dict(
                        c.EXECUTABLE_HASHES,
                        {c.MIRROR + "/" + executable.name: "0" * 64},
                    ),
                    self.assertRaisesRegex(c.Invalid, "b2_final_mirror_hash"),
                ):
                    c.b2_final_inventory(evidence, bundle)
                self.assertEqual(c.b2_final_inventory(evidence, bundle), {})
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.readlink(link), "/toolchain/" + c.MIRROR)
            self.assertEqual(c.sha256(executable.read_bytes()), expected_hash)

    def physical_model(
        self,
        *,
        source_hashes: dict[str, Any] | None = None,
        b2u: bool = False,
    ) -> Iterator[dict[str, Any]]:
        """Yield a contract-valid model with an optional real source inventory."""
        from unittest.mock import patch

        import contract as c
        from isolation import write_private

        # This models the sealed upstream records; it does not run the parent loop.
        assert type(b2u) is bool
        suite = c.B2U_SUITE_CONTRACT if b2u else c.B2_SUITE_CONTRACT
        key_cases = c.B2U_CASES if b2u else c.B2_CASES
        key_commands = c.B2U_COMMANDS if b2u else c.B2_COMMANDS
        key_checkpoints = c.B2U_CHECKPOINT_IDS if b2u else c.B2_CHECKPOINT_IDS
        key_command = c.b2u_command if b2u else c.b2_command
        key_prefix = "b2u" if b2u else "b2"
        key_group = "B2U" if b2u else "B2"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = (
                B2ConfiguredRemovalLedgerTests() if b2u else B2BudgetTests()
            ).fixture(root)
            evidence = root / "evidence"
            sources: c.Record = (
                {name: "0" * 64 for name in c.B2_SOURCES}
                if source_hashes is None
                else cast(c.Record, source_hashes)
            )
            mirror = bundle / c.MIRROR
            mirror.mkdir(parents=True, mode=0o700)
            provider = mirror / "terraform-provider-auth0_v1.56.0"
            provider.write_bytes(b"unit authenticated provider")
            provider.chmod(0o400)
            qualified = c.sha256((bundle / "bundle.json").read_bytes())
            with (
                patch.object(c, "QUALIFIED_BUNDLE_HASH", qualified),
                patch.dict(
                    c.EXECUTABLE_HASHES,
                    {c.MIRROR + "/" + provider.name: c.sha256(provider.read_bytes())},
                ),
            ):
                ledger = c.BudgetLedger(path, suite)
                ledger.reserve("unit-b2-run", evidence, sources, bundle)
                evidence.mkdir(mode=0o700)
                current = ledger.current
                assert current is not None
                run = (
                    B2ConfiguredRemovalRecordTests() if b2u else B2RunTests()
                ).run_record()
                run["source_file_hashes"] = sources
                c.mapping(run["grant_binding"])["source_hashes"] = sources
                summary = (
                    B2ConfiguredRemovalRecordTests() if b2u else B2SummaryTests()
                ).summary()
                manifests: c.Record = {}
                records: dict[str, c.Record] = {}
                compatibility = cast(
                    dict[str, c.Record], C5RunnerTests().case_evidence("C5C")[1]
                )
                previous: c.Record = {}
                for checkpoint in suite.checkpoint_ids:
                    row: Any
                    if checkpoint in key_checkpoints:
                        record = (
                            B2ConfiguredRemovalCheckpointTests()
                            if b2u
                            else B2CheckpointTests()
                        ).checkpoint(checkpoint)
                        case = (
                            c.B2U_CHECKPOINT_CASES[checkpoint]
                            if b2u
                            else checkpoint[:3]
                        )
                    else:
                        record = cast(c.Record, LifecycleSchemaTests().checkpoint())
                        case = "C5C" if checkpoint.startswith("C5C") else "LC"
                        initial = checkpoint == case + "0"
                        record.update({"checkpoint_id": checkpoint, "case_id": case})
                        if case == "C5C":
                            row = None if initial else c.c5_command(checkpoint)
                            stage = "B" if row is None else row.stage
                            record.update(
                                {
                                    "schema": c.C5_CHECKPOINT_SCHEMA,
                                    "stage_id": "initial" if initial else stage,
                                    "variant": c.C5_VARIANTS[case],
                                    "operation_result": "pass",
                                    "completion_state": "complete",
                                    "response_observations": compatibility[checkpoint][
                                        "response_observations"
                                    ],
                                }
                            )
                            channel, marker = c.c5_input(stage)
                            outcome = None if row is None else c.c5_expected_exit(row)
                            counts = c.mapping(compatibility[checkpoint]["counts"])
                        else:
                            row = None if initial else c.lifecycle_command(checkpoint)
                            stage = "LC1" if row is None else row.stage
                            channel, marker = c.lifecycle_input(stage)
                            outcome = (
                                None
                                if row is None
                                else {
                                    "command_id": checkpoint,
                                    "exit": row.expected_exit,
                                    "signal": None,
                                    "not_started": False,
                                }
                            )
                            counts = c.counters(
                                c.CHECKPOINT_IDS.index(checkpoint)
                                >= c.CHECKPOINT_IDS.index("LC1_validate")
                            )
                            steps = c.LIFECYCLE_WINDOWS.get(checkpoint, ())
                            counts.update(
                                {
                                    "received": len(steps),
                                    "admitted": len(steps),
                                    "completed": len(steps),
                                    "tls_connections": len(steps),
                                    "effects": sum(
                                        step
                                        in ("CREATE", "METHOD", "SECRET1", "SECRET2")
                                        for step in steps
                                    ),
                                }
                            )
                        c.mapping(record["input_binding"]).update(
                            {"login_channel": channel, "marker": marker}
                        )
                        record.update(
                            {
                                "commands": []
                                if outcome is None
                                else [{"actual": outcome, "expected": outcome}],
                                "counts": counts,
                                "uncertainty": c.uncertainties(
                                    counts["attempted"] is None
                                ),
                            }
                        )
                    record.update(
                        {
                            "run_id": "unit-b2-run",
                            "source_hashes": sources,
                            "evidence_profile": suite.profile,
                            "predecessor_manifest_sha256": previous.get(case),
                            "bundle_manifest_sha256": qualified,
                        }
                    )
                    record["fixture_hashes"] = {
                        name: sources[name]
                        for name in c.mapping(record["fixture_hashes"])
                    }
                    if case in key_cases:
                        c.mapping(record["input_binding"]).update(
                            {
                                "source_hashes": sources,
                                "fixture_sha256": sources[c.B2_FIXTURES[0]],
                                "lock_sha256": sources[c.B2_FIXTURES[1]],
                            }
                        )
                    artifact = c.mapping(c.sequence(record["artifacts"])[0])
                    artifact.update(
                        {
                            "bytes": 2,
                            "sha256": c.sha256(b"x\n"),
                            "copy_sha256": c.sha256(b"x\n"),
                            "original_path": case + "/outputs/work/main.tf",
                            "copy_path": "checkpoints/"
                            + checkpoint
                            + "/outputs/work/main.tf",
                        }
                    )
                    for raw_name in (artifact["original_path"], artifact["copy_path"]):
                        name = c.string(raw_name)
                        output = evidence / name
                        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                        if not output.exists():
                            write_private(output, b"x\n")
                    c.validate_checkpoint(c.strict_json(c.encode(record)), suite=suite)
                    raw = c.encode(record)
                    write_private(
                        evidence / "checkpoints" / checkpoint / "manifest.json", raw
                    )
                    manifests[checkpoint] = c.sha256(raw)
                    previous[case] = c.sha256(raw)
                    records[checkpoint] = record
                    if checkpoint in key_checkpoints and checkpoint != case + "0":
                        finding: c.Record = {
                            "schema": key_prefix + "_findings_v1",
                            "case_id": case,
                            "checkpoint_id": checkpoint,
                            "source_hashes": sources,
                            "originals_manifest_ref": "checkpoints/"
                            + checkpoint
                            + "/manifest.json",
                            "originals_manifest_sha256": c.sha256(raw),
                            "findings": [],
                            "complete": True,
                        }
                        (
                            c.validate_b2u_finding_manifest
                            if b2u
                            else c.validate_b2_finding_manifest
                        )(finding)
                        write_private(
                            evidence / "checkpoints" / checkpoint / "findings.json",
                            c.encode(finding),
                        )
                groups = c.mapping(current["group_observed"])
                admissions: list[c.JSON] = []
                observed: c.Record = {field: 0 for field in c.BUDGET_FIELDS}
                owners: tuple[str, ...]
                graph = (
                    "Q0_probe",
                    *(
                        case + "_" + command
                        for case in ("Q2", "Q1")
                        for command in c.COMMAND_IDS
                    ),
                    *(row.checkpoint for row in c.LIFECYCLE_COMMANDS),
                    *(row.checkpoint for row in c.C5_COMMANDS if row.case_id == "C5C"),
                    *(row.checkpoint for row in key_commands),
                )
                for checkpoint in graph:
                    measured = {field: 0 for field in c.BUDGET_FIELDS}
                    measured["plugin_connections"] = 1
                    if checkpoint in key_checkpoints:
                        row = key_command(checkpoint)
                        case, stage, command = row.case_id, row.stage, row.command
                        steps = (c.B2U_WINDOWS if b2u else c.B2_WINDOWS).get(
                            checkpoint, ()
                        )
                        owners = (key_group, case, case + "_" + stage)
                        actual = c.b2_expected_exit(row)
                    elif checkpoint.startswith("C5"):
                        row = c.c5_command(checkpoint)
                        case, stage, command = row.case_id, row.stage, row.command
                        steps = c.C5_WINDOWS.get(checkpoint, ())
                        owners = ("compatibility", "C5C", "C5C_" + stage)
                        actual = c.c5_expected_exit(row)
                    elif checkpoint.startswith("LC"):
                        row = c.lifecycle_command(checkpoint)
                        case, stage, command = "LC", row.stage, row.command
                        steps = c.LIFECYCLE_WINDOWS.get(checkpoint, ())
                        owners = ("compatibility", "LC", stage)
                        actual = {
                            "command_id": checkpoint,
                            "exit": row.expected_exit,
                            "signal": None,
                            "not_started": False,
                        }
                    else:
                        case, command = checkpoint.split("_", 1)
                        steps = (
                            ("CREATE", "METHOD", "SECRET1", "GET", "GET", "GET")
                            if checkpoint == "Q1_apply"
                            else ()
                        )
                        owners = ("compatibility", "Q")
                        actual = {
                            "command_id": checkpoint,
                            "exit": 2
                            if checkpoint == "Q1_plan"
                            else 1
                            if checkpoint in ("Q2_plan", "Q2_apply")
                            else 0,
                            "signal": None,
                            "not_started": False,
                        }
                    measured["received"] = len(steps)
                    measured["effects"] = sum(
                        step
                        in (
                            ("CREATE", "NULLABLE", "TYPED")
                            if b2u and case in key_cases
                            else ("CREATE", "METHOD", "SECRET1", "SECRET2")
                        )
                        for step in steps
                    )
                    measured["tls_connections"] = (
                        1
                        if checkpoint == "Q1_apply"
                        else 4
                        if checkpoint == "Q2_plan"
                        else len(steps)
                    )
                    measured["tls_failures"] = 4 if checkpoint == "Q2_plan" else 0
                    for field, amount in measured.items():
                        observed[field] = c.integer(observed[field]) + amount
                        for owner in owners:
                            group = c.mapping(groups[owner])
                            group[field] = c.integer(group[field]) + amount
                    admissions.append(
                        {
                            "case_id": case,
                            "checkpoint_id": checkpoint,
                            "command_id": command,
                            "status": "complete",
                            "observed": cast(c.Record, measured),
                            "actual_exit": actual,
                            "manifest_sha256": manifests.get(checkpoint),
                            "registry_sha256": None,
                        }
                    )
                assert observed == c.mapping(summary["grant_status"])["observed"]
                current.update(
                    {
                        "checkpoint_admissions": admissions,
                        "checkpoint_manifests": manifests,
                        "observed": observed,
                    }
                )
                ledger.counts.update(observed)
                summary["grant_status"] = ledger.status_projection()
                for field, names in (
                    ("checkpoint_manifests", c.CHECKPOINT_IDS),
                    (
                        "compatibility_c5_checkpoint_manifests",
                        c.B2_COMPATIBILITY_CHECKPOINTS,
                    ),
                    (key_prefix + "_checkpoint_manifests", key_checkpoints),
                ):
                    run[field] = {name: manifests[name] for name in names}
                # Include the actual TF_DATA_DIR mirror layout in every full-scale
                # success, negative and failure settlement model.
                for mirror_case in ("Q1", "Q2", "LC", "C5C", *key_cases):
                    mirror_relative = (
                        mirror_case
                        + "/outputs/tfdata/providers/"
                        + c.MIRROR.removeprefix("mirror/")
                    )
                    mirror_parent = evidence
                    for component in Path(mirror_relative).parts[:-1]:
                        mirror_parent /= component
                        mirror_parent.mkdir(mode=0o700, exist_ok=True)
                    os.symlink(
                        "/toolchain/" + c.MIRROR,
                        evidence / mirror_relative,
                        target_is_directory=True,
                    )
                try:
                    yield {
                        "root": root,
                        "path": path,
                        "bundle": bundle,
                        "evidence": evidence,
                        "ledger": ledger,
                        "current": current,
                        "run": run,
                        "summary": summary,
                        "sources": sources,
                        "qualified": qualified,
                        "records": records,
                        "manifests": manifests,
                        "admissions": admissions,
                        "observed": observed,
                        "suite": suite,
                    }
                finally:
                    ledger.close()

    def test_valid_physical_settlement_uses_real_closed_validators_and_ledger(
        self,
    ) -> None:
        import time

        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        for model in self.physical_model():
            evidence, bundle, path = model["evidence"], model["bundle"], model["path"]
            ledger, current = model["ledger"], model["current"]
            run, summary, sources = model["run"], model["summary"], model["sources"]
            manifests, admissions = model["manifests"], model["admissions"]
            observed = model["observed"]
            c.validate_b2_record_sizes(run, summary)
            for name, value in (("run", run), ("summary", summary)):
                write_private(evidence / (name + ".json"), c.encode(value))
            terminal: c.Record = {
                "schema": "b2_terminal_v1",
                "suite": c.B2_SUITE,
                "profile": c.B2_PROFILE,
                "result": "proof_complete_hazards_excluded",
                "proof_completion": "complete",
                "operation_admissibility": "exclusions_required",
                "source_hashes": sources,
                "run_ref": "run.json",
                "summary_ref": "summary.json",
                "run_sha256": c.sha256(c.encode(run)),
                "summary_sha256": c.sha256(c.encode(summary)),
                "primary_safe_code": None,
                "finalization_safe_code": None,
                "settlement": "pending",
            }
            write_private(
                evidence / "terminal.json", c.encode(c.validate_b2_terminal(terminal))
            )
            for case in (*c.C5_TERMINATION_CASES[:10], "C5C", *c.B2_CASES):
                family_root = evidence / case
                family_root.mkdir(mode=0o700, exist_ok=True)
                write_private(
                    family_root / "outer-lifetime.json",
                    c.encode(
                        {
                            "all_owned_dead": True,
                            "reap_complete": True,
                            "namespace_identified": True,
                        }
                    ),
                )
            scanner = Scanner({})
            for file in evidence.rglob("*"):
                if file.is_file():
                    scanner.artifact(file)
            physical = c.b2_final_inventory(evidence, bundle, synchronize=True)
            manifest: c.Record = {
                "schema": "b2_final_evidence_v1",
                "source_hashes": sources,
                "files": physical,
                "physical_count": len(physical),
                "physical_bytes": sum(
                    c.integer(c.mapping(item)["bytes"]) for item in physical.values()
                ),
            }
            write_private(evidence / "final-evidence.json", c.encode(manifest))
            scanner.artifact(evidence / "final-evidence.json")
            ledger.complete_b2(observed, deadline=time.monotonic() + 120.0)
            assert (
                current["status"] == "verified_complete"
                and current["completion_kind"] == "hazards_excluded"
            )
            assert current["final_evidence"] == {
                name: c.mapping(item)["sha256"] for name, item in physical.items()
            }
            assert current["reserved"] == {field: 0 for field in c.BUDGET_FIELDS}
            persisted = c.mapping(
                c.sequence(c.mapping(c.strict_json(path.read_bytes()))["runs"])[0]
            )
            assert persisted["completion"] == current["completion"]
            self.assertEqual(
                (len(manifests), len(admissions), len(physical)), (176, 190, 488)
            )
            self.assertEqual((observed["received"], observed["effects"]), (62, 16))


class B2FinalizationFlowTests(unittest.TestCase):
    """Exercise real physical finalization after modeled, sealed execution."""

    def prepare_originals(
        self,
        model: dict[str, Any],
        *,
        hazards: bool,
        finalization_failure: bool = False,
        unexpected: bool = False,
        terminal_failure: bool = False,
        scale: bool = True,
        modeled_cases: bool = False,
        final_file_reservation: int | None = None,
    ) -> None:
        import hashlib
        from typing import Any

        import contract as c
        from artifact_scan import (
            Scanner,
            b2_response_observation,
            c5_response_observation,
        )
        from isolation import input_role, write_private
        from synthetic_api import (
            CLIENT_PATH,
            CREATE,
            b2_configuration,
            b2_create_request,
            b2_response,
        )

        evidence = cast(Path, model["evidence"])
        records = cast(dict[str, Any], model["records"])
        manifests, sources = model["manifests"], model["sources"]
        run = model["run"]
        suite = model.get("suite", c.B2_SUITE_CONTRACT)
        # Worker fixtures receive actual originals. Independent bounded and
        # full-scale fixtures share one model; scale retains the 84/85 shape.
        assert not modeled_cases or suite.b2u and not scale
        assert not suite.b2u or not unexpected
        names = (
            *c.C5_TERMINATION_CASES[:10],
            "C5C",
            *(() if suite.b2u else c.B2_CASES),
        )
        channels_by_case: dict[str, dict[str, str]] = {}
        registries: dict[str, c.Record] = {}
        row: Any
        responses: list[c.JSON]
        entries: list[c.JSON]
        record: Any
        for name in names:
            case = (
                "Q0" if name == "Q0-peer" else "Q4" if name.startswith("Q4-") else name
            )
            keys = (
                c.b2_channel_roles(case)
                if case in c.B2_CASES
                else ("old", "new")
                if case == "Q3"
                else ("token", "initial_secret", "login_v1", "login_v2")
            )
            channels = {
                key: "gmi_"
                + key
                + "_"
                + hashlib.sha256((name + key).encode()).hexdigest()[:48]
                for key in keys
            }
            channels_by_case[name] = channels
            inputs = evidence / name / "inputs"
            outputs = evidence / name / "outputs"
            inputs.mkdir(parents=True, exist_ok=True, mode=0o700)
            outputs.mkdir(parents=True, exist_ok=True, mode=0o700)
            for filename, data in (
                (
                    "synthetic-inputs.json",
                    c.encode({key: value for key, value in channels.items()}),
                ),
                ("endpoint.json", c.encode(run["endpoint"])),
                ("server.pem", b"public-server"),
                ("ca.pem", b"public-ca"),
            ):
                write_private(inputs / filename, data)
            if name == "Q0-peer":
                write_private(inputs / "peer.json", c.encode({"port": 12346}))
            if case == "Q3":
                (outputs / "tmp").mkdir(mode=0o700)
                write_private(
                    outputs / "tmp/absolute-canary.txt",
                    (channels["old"] + " " + channels["new"]).encode(),
                )
            if case in c.B2_CASES:
                configuration = b2_configuration(case, "public-ca", channels)
                create = b2_create_request(configuration)
                write_private(inputs / "b2-configuration.json", c.encode(configuration))
                effect = {
                    **create,
                    "client_id": "gmi-synthetic-client",
                    "client_secret": channels["G"],
                }
                write_private(inputs / "effect-1.json", c.encode(effect))
                number = 0
                for row in (item for item in c.B2_COMMANDS if item.case_id == case):
                    responses = []
                    for ordinal, step in enumerate(
                        c.B2_WINDOWS.get(row.checkpoint, ()), 1
                    ):
                        number += 1
                        creating = step == "CREATE"
                        body = c.encode(create) if creating else b""
                        request = (
                            f"{'POST' if creating else 'GET'} {'/api/v2/clients' if creating else CLIENT_PATH} HTTP/1.1\r\nHost: 127.0.0.1:12345\r\nAuthorization: Bearer {channels['T']}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
                        ).encode() + body
                        body = c.encode(
                            b2_response(case, row.stage, "public-server", channels)
                        )
                        response = (
                            f"HTTP/1.1 {201 if creating else 200} OK\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
                        ).encode() + body
                        write_private(inputs / f"request-{number}.http", request)
                        write_private(inputs / f"response-{number}.http", response)
                        responses.append(
                            b2_response_observation(
                                row.checkpoint,
                                ordinal,
                                inputs / f"request-{number}.http",
                                inputs / f"response-{number}.http",
                                inputs / "effect-1.json",
                                "public-server",
                                configuration,
                                channels,
                            )
                        )
                    records[row.checkpoint]["response_observations"] = responses
            if case == "C5C":
                for row in (item for item in c.C5_COMMANDS if item.case_id == case):
                    responses = []
                    for ordinal, old in enumerate(
                        records[row.checkpoint]["response_observations"], 1
                    ):
                        step = c.C5_WINDOWS[row.checkpoint][ordinal - 1]
                        response_body: c.Record = {"client_id": "gmi-synthetic-client"}
                        if step != "SELECT":
                            revision = old["service_revision"]
                            response_body.update(CREATE)
                            response_body["token_endpoint_auth_method"] = (
                                "client_secret_post"
                                if revision == 1
                                else "client_secret_basic"
                            )
                            response_body["client_secret"] = channels[
                                "initial_secret"
                                if revision < 3
                                else "login_v1"
                                if revision == 3
                                else "login_v2"
                            ]
                        raw_body = c.encode(response_body)
                        response = (
                            f"HTTP/1.1 {201 if step == 'CREATE' else 200} OK\r\nContent-Type: application/json\r\nContent-Length: {len(raw_body)}\r\n\r\n"
                        ).encode() + raw_body
                        write_private(
                            inputs / (Path(old["response_path"]).name), response
                        )
                        responses.append(
                            c5_response_observation(
                                row.checkpoint,
                                ordinal,
                                old["request_ref"],
                                response,
                                channels,
                            )
                        )
                    records[row.checkpoint]["response_observations"] = responses
            entries = []
            for item in sorted(inputs.rglob("*")):
                relative = item.relative_to(inputs).as_posix()
                producer, classification = input_role(relative, case)
                entries.append(
                    {
                        "path": relative,
                        "sha256": c.sha256(item.read_bytes()),
                        "type": "file",
                        "bytes": item.stat().st_size,
                        "producer": producer,
                        "checkpoint_id": None,
                        "class": classification,
                    }
                )
            registry: c.Record = {
                "schema": "b2u_input_registry_v1"
                if suite.b2u
                else "b2_input_registry_v1",
                "entries": entries,
            }
            registries[name] = registry
            result_model: c.Record = {
                "case_id": case,
                "input_registry": registry,
                "required_artifacts": ["tmp/absolute-canary.txt"]
                if case == "Q3"
                else ["work/main.tf"]
                if case in ("LC", "C5C", *c.B2_CASES)
                else [],
            }
            write_private(evidence / name / "result.json", c.encode(result_model))
            write_private(
                evidence / name / "outer-lifetime.json",
                c.encode(
                    {
                        "all_owned_dead": True,
                        "reap_complete": True,
                        "namespace_identified": True,
                    }
                ),
            )
        from test_artifact_scan import B2StateTests

        from artifact_scan import b2_artifact_findings
        from synthetic_api import b2_pem

        for case in ("B2S", "B2H") if hazards and not suite.b2u else ():
            selected = [row for row in c.B2_COMMANDS if row.case_id == case]
            channels = channels_by_case[case]

            def state_bytes(
                stage: str,
                selected_case: str = case,
                selected_channels: dict[str, str] = channels,
            ) -> bytes:
                document: Any = B2StateTests().state(
                    selected_case, stage, 41 + c.B2_STAGES[selected_case].index(stage)
                )
                attrs = document["resources"][0]["instances"][0]["attributes"]
                if selected_case == "B2S" and stage == "N":
                    attrs["signing_keys"][0]["private_key"] = b2_pem(
                        selected_channels["HS"]
                    )
                if selected_case == "B2H" and stage != "E":
                    attrs["encryption_key"]["cert"] = b2_pem(selected_channels["HE"])
                return c.encode(document)

            write_private(
                evidence / case / "outputs/work/terraform.tfstate",
                state_bytes(c.B2_STAGES[case][-1]),
            )
            for position, row in enumerate(selected):
                applied = [
                    item.stage
                    for item in selected[: position + 1]
                    if item.command == "apply"
                ]
                if not applied:
                    continue
                raw = state_bytes(applied[-1])
                copied = (
                    evidence
                    / "checkpoints"
                    / row.checkpoint
                    / "outputs/work/terraform.tfstate"
                )
                write_private(copied, raw)
                scan = Scanner(channels, collect_locations=True)
                metadata = scan.artifact(copied)
                artifact = {
                    **metadata,
                    "original_path": case + "/outputs/work/terraform.tfstate",
                    "copy_path": copied.relative_to(evidence).as_posix(),
                    "copy_sha256": c.sha256(raw),
                    "mirror_target": None,
                    "mirror_target_sha256": None,
                }
                records[row.checkpoint]["artifacts"].append(artifact)
        if suite.b2u and (scale or modeled_cases):
            B2ConfiguredRemovalParentTests().prepare_scale_cases(model)
            channels_by_case.update(model["scale_channels"])
        snapshot_total = 0
        for ordinal, (checkpoint, record) in enumerate(records.items()):
            count = (
                (
                    (85 if ordinal < 8 else 84)
                    if suite.b2u
                    else (54 if ordinal < 172 else 53)
                )
                if scale
                else len(record["artifacts"])
            )
            assert len(record["artifacts"]) <= count
            case = record["case_id"]
            for index in range(count - len(record["artifacts"])):
                name = "work/scale-" + str(index).zfill(4) + ".txt"
                raw = b"scale clear\n"
                if unexpected and checkpoint == "B2H_E_05" and index == 0:
                    raw = (channels_by_case[case]["G"] + "\n").encode()
                original = evidence / case / "outputs" / name
                copy = evidence / "checkpoints" / checkpoint / "outputs" / name
                if not original.exists():
                    write_private(original, raw)
                write_private(copy, raw)
                record["artifacts"].append(
                    {
                        "logical_class": "scale_output",
                        "expected": False,
                        "exists": True,
                        "bytes": len(raw),
                        "sha256": c.sha256(raw),
                        "format": "text",
                        "check": "clear",
                        "completeness": "complete",
                        "original_path": case + "/outputs/" + name,
                        "copy_path": "checkpoints/" + checkpoint + "/outputs/" + name,
                        "copy_sha256": c.sha256(raw),
                        "mirror_target": None,
                        "mirror_target_sha256": None,
                    }
                )
            snapshot_total += count
        if scale:
            assert snapshot_total == 9500
        previous: dict[str, str] = {}
        for checkpoint, record in records.items():
            case = record["case_id"]
            new_case = suite.b2u and case in c.B2U_CASES
            if new_case and not (scale or modeled_cases):
                continue
            registry = (
                model["scale_registries"][checkpoint] if new_case else registries[case]
            )
            folder = evidence / "checkpoints" / checkpoint
            if checkpoint == case + "0" and not new_case:
                write_private(
                    evidence
                    / "checkpoints"
                    / (
                        "initial-registry.json"
                        if case == "LC"
                        else case + "-initial-registry.json"
                    ),
                    c.encode(registry),
                )
            record["predecessor_manifest_sha256"] = previous.get(case)
            if not new_case:
                record["input_binding"][
                    "regular_inputs_manifest_sha256"
                    if case in c.B2_CASES
                    else "registry_sha256"
                ] = c.sha256(c.encode(registry))
            directory = {
                "logical_class": "directory",
                "expected": True,
                "exists": True,
                "bytes": 0,
                "sha256": None,
                "format": "directory",
                "check": "clear",
                "completeness": "complete",
                "original_path": case + "/outputs/work",
                "copy_path": "checkpoints/" + checkpoint + "/outputs/work",
                "copy_sha256": None,
                "mirror_target": None,
                "mirror_target_sha256": None,
            }
            record["artifacts"].insert(0, directory)
            if new_case:
                for path in sorted((folder / "outputs").rglob("*")):
                    if path.is_dir() and path != folder / "outputs/work":
                        name = path.relative_to(folder / "outputs").as_posix()
                        record["artifacts"].insert(
                            0,
                            {
                                **directory,
                                "original_path": case + "/outputs/" + name,
                                "copy_path": "checkpoints/"
                                + checkpoint
                                + "/outputs/"
                                + name,
                            },
                        )
            for artifact in record["artifacts"]:
                if artifact["format"] != "directory":
                    artifact.update(
                        Scanner(
                            channels_by_case[case],
                            collect_locations=True,
                            collect_spans=new_case,
                        ).artifact(
                            evidence / artifact["copy_path"],
                            json_output=new_case
                            and artifact["copy_path"].endswith(
                                ("show_plan.stdout", "show_state.stdout")
                            ),
                        )
                    )
            if unexpected and checkpoint == "B2H_E_05":
                # G17AD forbids G in every engine artifact, including each
                # independently retained snapshot of an otherwise completed command.
                record.update(
                    {
                        "operation_result": "unexpected",
                        "omission": "fail",
                        "admissibility": "forbidden",
                        "control_result": "fail",
                        "proof_result": "valid_fail",
                        "completion_state": "stopped",
                        "primary_safe_code": "fixture_forbidden_persistence",
                    }
                )
            c.validate_checkpoint(record, suite=suite)
            raw = c.encode(record)
            (folder / "manifest.json").write_bytes(raw)
            manifests[checkpoint] = c.sha256(raw)
            previous[case] = c.sha256(raw)
            write_private(folder / "input-registry.json", c.encode(registry))
            if (case in c.B2_CASES or new_case) and checkpoint != case + "0":
                finding = {
                    "schema": "b2u_findings_v1" if new_case else "b2_findings_v1",
                    "case_id": case,
                    "checkpoint_id": checkpoint,
                    "source_hashes": sources,
                    "originals_manifest_ref": "checkpoints/"
                    + checkpoint
                    + "/manifest.json",
                    "originals_manifest_sha256": c.sha256(raw),
                    "findings": [],
                    "complete": True,
                }
                from artifact_scan import (
                    b2u_artifact_findings,
                    b2u_original_findings_from_copy,
                    b2u_scan_input_originals,
                )

                findings: list[c.JSON] = []
                original_findings: list[c.JSON] = []
                for artifact in record["artifacts"]:
                    if artifact["format"] == "directory":
                        continue
                    copied = evidence / artifact["copy_path"]
                    scan = Scanner(
                        channels_by_case[case],
                        collect_locations=True,
                        collect_spans=new_case,
                    )
                    metadata = scan.artifact(
                        copied,
                        json_output=new_case
                        and copied.name in ("show_plan.stdout", "show_state.stdout"),
                    )
                    copied_findings = (
                        b2u_artifact_findings if new_case else b2_artifact_findings
                    )(
                        evidence,
                        scan,
                        checkpoint,
                        artifact["copy_path"],
                        metadata,
                        "public-server",
                        snapshot=artifact,
                    )
                    findings.extend(copied_findings)
                    if new_case:
                        original_findings.extend(
                            b2u_original_findings_from_copy(
                                scan,
                                checkpoint,
                                artifact,
                                copied_findings,
                                "public-server",
                            )
                        )
                if new_case:
                    failures: list[str] = []
                    b2u_scan_input_originals(
                        evidence,
                        checkpoint,
                        registry,
                        channels_by_case[case],
                        "public-server",
                        original_findings,
                        failures,
                    )
                    assert not failures
                    findings = original_findings + findings
                if unexpected and checkpoint == "B2H_E_05":
                    forbidden = [
                        c.mapping(item)
                        for item in findings
                        if c.mapping(item)["expected"] is False
                    ]
                    # Scanner.text preserves both byte and UTF-8 decoded positions.
                    assert len(forbidden) == 2
                    assert {item["channel"] for item in forbidden} == {"G"}
                    assert {item["disposition"] for item in forbidden} == {
                        "forbidden_secret"
                    }
                    assert {item["artifact_ref"] for item in forbidden} == {
                        "checkpoints/B2H_E_05/outputs/work/scale-0000.txt",
                    }
                    assert len({item["location"] for item in forbidden}) == 2
                    assert all(
                        c.mapping(item)["expected"] is True
                        or c.mapping(item) in forbidden
                        for item in findings
                    )
                else:
                    assert all(c.mapping(item)["expected"] is True for item in findings)
                finding["findings"] = findings
                (
                    c.validate_b2u_finding_manifest
                    if new_case
                    else c.validate_b2_finding_manifest
                )(finding)
                (folder / "findings.json").write_bytes(c.encode(finding))
        count = sum(1 for item in evidence.rglob("*") if item.is_file())
        padding = evidence / "Q0" / "outputs"
        # Five canonical files, one failure record and (only on uncertain
        # terminal writes) the retained previous terminal consume physical slots.
        final_slots = (
            7 if terminal_failure else 6 if finalization_failure or unexpected else 5
        )
        if final_file_reservation is not None:
            # Fault outcomes retain different canonical/previous/late records.
            # Only clear unit padding changes; the 12,000-file ceiling and all
            # 9,500 snapshot bindings stay fixed.
            assert final_file_reservation in (4, 5, 6, 8)
            assert finalization_failure and not unexpected and not terminal_failure
            final_slots = final_file_reservation
        retained_target = 12000 - final_slots if scale else count
        for index in range(retained_target - count):
            write_private(
                padding / ("padding-" + str(index).zfill(4) + ".txt"),
                b"independent clear original\n",
            )
        assert (
            sum(1 for item in evidence.rglob("*") if item.is_file()) == retained_target
        )
        assert sum(len(record["producer_windows"]) for record in records.values()) == (
            452 if suite.b2u else 704
        )
        model["channels_by_case"] = channels_by_case

    def exercise_finalization(
        self,
        model: dict[str, Any],
        *,
        scan_failure_after: int | None = None,
        unexpected: bool = False,
        terminal_failure: str | None = None,
        decode_failure: bool = False,
        decode_variant: str = "malformed",
        finding_complete_flip: bool = False,
        invalid_mode: str | None = None,
        expected_physical: int = 12000,
        expected_primary: str = "fixture_forbidden_persistence",
    ) -> dict[str, Any]:
        import shutil
        from contextlib import redirect_stdout
        from io import StringIO
        from types import FrameType
        from unittest.mock import MagicMock, patch

        import contract as c
        import isolation
        import run_proof as runner
        from isolation import write_private

        root, evidence, bundle = model["root"], model["evidence"], model["bundle"]
        suite = model.get("suite", c.B2_SUITE_CONTRACT)
        key_cases = c.B2U_CASES if suite.b2u else c.B2_CASES
        key_checkpoints = c.B2U_CHECKPOINT_IDS if suite.b2u else c.B2_CHECKPOINT_IDS
        sources, qualified, current = (
            model["sources"],
            model["qualified"],
            model["current"],
        )
        run, summary, admissions = model["run"], model["summary"], model["admissions"]
        records, manifests = model["records"], model["manifests"]
        target = root / "canonical"
        external_root = root / "external"
        external_root.mkdir(mode=0o700)
        external_path = external_root / "native-budget.json"
        write_private(external_path, c.encode(c.empty_budget(suite)))
        write_private(external_root / "native-budget.lock", b"")
        external = c.BudgetLedger(external_path, suite)
        external.reserve("unit-b2-run", target, sources, bundle)
        assert external.current is not None
        for key in (
            "checkpoint_admissions",
            "checkpoint_manifests",
            "observed",
            "group_observed",
        ):
            external.current[key] = current[key]
        external.current["observed"] = external.counts
        budget = MagicMock()
        budget.counts = external.counts
        budget.current = external.current
        budget.status_projection.side_effect = external.status_projection
        budget.complete_b2.side_effect = external.complete_b2
        budget.complete_b2u.side_effect = external.complete_b2u
        budget.close.side_effect = external.close
        budget.quarantine.side_effect = external.quarantine
        from artifact_scan import Scanner

        original_artifact = Scanner.artifact
        original_fsync = os.fsync
        snapshot_reads = 0
        terminal_fault_observed = False
        decode_fault_observed = False
        final_case = "B2UH" if suite.b2u else "B2H"
        final_checkpoint = "B2UH_V_05" if suite.b2u else "B2H_E_05"
        decode_path = (
            target / "checkpoints" / final_checkpoint / "outputs/work/terraform.tfstate"
        )
        decode_raw = (
            b'{"value":"' + model["channels_by_case"][final_case]["G"].encode() + b'"'
            if decode_failure
            else b""
        )
        assert decode_variant in ("malformed", "trailing", "escaped", "foreign")
        assert decode_variant == "malformed" or suite.b2u and decode_failure
        if decode_failure and decode_variant != "malformed":
            marker = (
                model["channels_by_case"]["B2UP"]["T"]
                if decode_variant == "foreign"
                else model["channels_by_case"][final_case]["G"]
            )
            escaped = "".join(chr(92) + f"u{ord(char):04x}" for char in marker)
            decode_raw = (
                b'{"value":"' + escaped.encode() + b'"}\nnull\n'
                if decode_variant == "escaped"
                else c.encode({"value": marker}) + b"null\n"
            )
        assert terminal_failure in (None, "write_after", "fsync")
        assert not decode_failure or (
            scan_failure_after is None and terminal_failure is None
        )

        def write_terminal(
            path: Path, value: bytes, *, producer: str = "worker"
        ) -> None:
            nonlocal terminal_fault_observed
            write_private(path, value, producer=producer)
            if (
                terminal_failure == "write_after"
                and path == target / "terminal.json"
                and not terminal_fault_observed
            ):
                terminal_fault_observed = True
                raise OSError("unit_terminal_write")

        def sync_terminal(descriptor: int) -> None:
            nonlocal terminal_fault_observed
            if (
                terminal_failure == "fsync"
                and not terminal_fault_observed
                and Path(os.readlink("/proc/self/fd/" + str(descriptor)))
                == target / "terminal.json"
            ):
                terminal_fault_observed = True
                raise OSError("unit_terminal_fsync")
            original_fsync(descriptor)

        def scan_original(
            scanner: Scanner,
            path: Path,
            *,
            json_output: bool = False,
            wire_json: bool = False,
        ) -> c.Record:
            nonlocal snapshot_reads, decode_fault_observed
            if decode_failure and path == decode_path and not decode_fault_observed:
                # Inject a test-owned read race after canonical hash verification;
                # the actual Scanner must decode and retain the changed bytes.
                decode_fault_observed = True
                path.write_bytes(decode_raw)
            if (
                scan_failure_after is not None
                and path.is_relative_to(target / "checkpoints")
                and "outputs" in path.parts
            ):
                snapshot_reads += 1
                if snapshot_reads == scan_failure_after:
                    raise c.Invalid("unit_final_scan")
            return original_artifact(
                scanner, path, json_output=json_output, wire_json=wire_json
            )

        captured: list[dict[str, Any]] = []

        def install(frame: FrameType, event: str, arg: object) -> Any:
            if (
                frame.f_code is not runner.main.__code__
                or event != "line"
                or "finalize_c5_failure" not in frame.f_locals
            ):
                return install
            sys.settrace(None)
            state = frame.f_locals
            for child in evidence.iterdir():
                if child.is_dir():
                    shutil.copytree(child, target / child.name, symlinks=True)
                else:
                    shutil.copy2(child, target / child.name)
            if finding_complete_flip:
                finding_path = target / "checkpoints/B2M_B_07/findings.json"
                finding = c.validate_b2_finding_manifest(
                    c.strict_json(finding_path.read_bytes())
                )
                finding["complete"] = not finding["complete"]
                finding_path.write_bytes(c.encode(finding))
            captured.append(state)
            identity = c.sequence(run["isolation_check_results"])[0]
            for raw in c.sequence(summary["cases"]):
                value = c.mapping(raw)
                name = c.string(value["id"])
                observation = c.mapping(value["observation"])
                state["results"][name] = {
                    "provider_ran": c.mapping(value["request_counts"])["attempted"]
                    is None,
                    "counts": value["request_counts"],
                    "expected_exit": value["expected_exit"],
                    "actual_exit": value["actual_exit"],
                    "findings": value["safe_findings"],
                    "ledger_metadata": observation["ledger_metadata"],
                    "isolation": identity,
                    "required_artifacts": [],
                }
            compatibility = cast(c.Record, C5RunnerTests().case_evidence("C5C")[0])
            compatibility.update({"isolation": identity, "required_artifacts": []})
            state["results"]["C5C"] = compatibility
            for case in key_cases:
                state["results"][case] = {
                    "isolation": identity,
                    "required_artifacts": [],
                }
            from types import SimpleNamespace

            charged: set[str] = set()

            def create_case(
                name: str,
                case_id: str,
                mode: str = "case",
                peer_port: int | None = None,
                fault: str | None = None,
            ) -> Any:
                state["created_names"].append(name)
                state["stopped_at"] = name
                return SimpleNamespace(
                    evidence=target / name,
                    configuration={"case_id": case_id, "mode": mode},
                    send=lambda value: None,
                )

            def drive(
                instance: Any, pause_peer: bool = False, expected_fault: bool = False
            ) -> dict[str, Any]:
                name = instance.evidence.name
                case = instance.configuration["case_id"]
                if name not in charged:
                    charged.add(name)
                    if name != "Q0-peer":
                        for admission in admissions:
                            if admission["case_id"] == case:
                                for field in c.BUDGET_FIELDS:
                                    external.counts[field] += admission["observed"][
                                        field
                                    ]
                    state["lifetime_records"].append(
                        {
                            "all_owned_dead": True,
                            "reap_complete": True,
                            "namespace_identified": True,
                        }
                    )
                state["verified_names"].add(name)
                for checkpoint, record in records.items():
                    if record["case_id"] == case:
                        state["checkpoint_records"][checkpoint] = record
                        state["checkpoint_hashes"][checkpoint] = manifests[checkpoint]
                state["reconciled_counts"].update(external.counts)
                if case == model.get("stopped_case"):
                    stop_code = model["stop_code"]
                    if model.get("pending_exit"):
                        state["verified_names"].discard(name)
                        assert (
                            records[next(reversed(records))]["primary_safe_code"]
                            is None
                        )
                        raise c.Invalid(stop_code)
                    if model.get("pre_admission_stop"):
                        assert (
                            records[next(reversed(records))]["primary_safe_code"]
                            is None
                        )
                    else:
                        assert (
                            records[next(reversed(records))]["primary_safe_code"]
                            == stop_code
                        )
                    if model["invalid_checkpoint"]:
                        raise c.Invalid(stop_code)
                    raise c.Failure(stop_code)
                result_value = dict(state["results"][case])
                result_value["exit"] = 2 if expected_fault else 0
                return result_value

            state["create_case"] = create_case
            state["drive"] = drive
            return None

        with (
            patch.object(c, "check_environment"),
            patch.object(c, "validate_bundle", return_value=({}, qualified)),
            patch.object(c, "source_inventory", return_value=sources),
            patch.object(
                c,
                "parse_cli",
                side_effect=[
                    (suite, bundle, target),
                    c.Invalid("unit_guard"),
                    c.Invalid("unit_guard"),
                ],
            ),
            patch.object(c, "ledger_path", return_value=root / "unused"),
            patch.object(c, "BudgetLedger", return_value=budget),
            patch.object(isolation, "OwnedNamespace") as native,
            patch.object(Scanner, "artifact", scan_original),
            patch.object(isolation, "write_private", write_terminal),
            patch.object(os, "fsync", sync_terminal),
            redirect_stdout(StringIO()),
        ):
            sys.settrace(install)
            try:
                status = runner.main()
            finally:
                sys.settrace(None)
            native.assert_not_called()
        assert len(captured) == 1
        if suite.b2u and model.get("stopped_case") is not None:
            assert not unexpected and not decode_failure
            assert (
                not finding_complete_flip
                and invalid_mode is None
                and scan_failure_after is None
            )
            pending = model.get("pending_exit", False)
            assert not pending or terminal_failure is None
            assert terminal_fault_observed is (terminal_failure is not None)
            invalid_stop = (
                pending
                or model.get("invalid_checkpoint", False)
                or terminal_failure is not None
            )
            assert status == (2 if invalid_stop else 1), (
                status,
                captured[0]["b2_primary_safe_code"],
                captured[0]["b2_finalization_safe_code"],
            )
            assert captured[0]["canonical_complete"] is (not pending)
            budget.complete_b2u.assert_not_called()
            terminal = c.validate_b2u_terminal(
                c.strict_json((target / "terminal.json").read_bytes())
            )
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            assert terminal["result"] == ("invalid" if invalid_stop else "valid_fail")
            assert terminal["settlement"] == "quarantined"
            assert (
                terminal["primary_safe_code"]
                == failure["primary_safe_code"]
                == model["stop_code"]
            )
            assert (
                terminal["finalization_safe_code"]
                == failure["finalization_safe_code"]
                == (
                    "b2_failure_terminal_incomplete"
                    if terminal_failure
                    else "malformed_json"
                    if pending
                    else None
                )
            )
            if terminal_failure:
                previous = c.validate_b2u_terminal(
                    c.strict_json(
                        (target / "terminal-before-write-failure.json").read_bytes()
                    )
                )
                assert previous["result"] == "valid_fail"
                assert previous["primary_safe_code"] == terminal["primary_safe_code"]
                assert previous["finalization_safe_code"] is None
                assert failure["finalization_failures"] == [
                    {
                        "phase": "b2_failure_terminal_incomplete",
                        "safe_code": "b2_failure_terminal_incomplete",
                    }
                ]
            final_summary = c.validate_summary(
                c.strict_json((target / "summary.json").read_bytes()), suite
            )
            final_run = c.validate_run(
                c.strict_json((target / "run.json").read_bytes()), suite
            )
            sizes = c.validate_b2u_record_sizes(final_run, final_summary)
            physical = c.b2u_final_inventory(
                target,
                bundle,
                synchronize=True,
                deadline=cast(float, captured[0]["final_scan_started"]) + 120.0,
            )
            manifest = c.mapping(
                c.strict_json((target / "final-evidence.json").read_bytes())
            )
            assert manifest["files"] == physical
            assert len(physical) == expected_physical - 1
            assert (
                sum(path.is_file() for path in target.rglob("*")) == expected_physical
            )
            external_value = c.mapping(c.strict_json(external_path.read_bytes()))
            final = c.mapping(c.sequence(external_value["runs"])[0])
            completion = c.mapping(final["completion"])
            assert (
                external_value["blocked"] is True and final["status"] == "quarantined"
            )
            assert final["reserved"] == suite.limits
            assert completion["completion_kind"] == "none"
            assert final["counts_complete"] is (not pending)
            assert completion["observed"] == (None if pending else final["observed"])
            assert completion["final_manifest_sha256"] == c.sha256(
                (target / "final-evidence.json").read_bytes()
            )
            assert (
                final_run["proof_completion"]
                == final_summary["proof_completion"]
                == "incomplete"
            )
            assert (
                final_run["operation_admissibility"]
                == final_summary["operation_admissibility"]
                == "blocked"
            )
            for field in c.BUDGET_FIELDS:
                assert c.integer(
                    c.mapping(final["conservative_consumption"])[field]
                ) >= c.integer(c.mapping(final["observed"])[field])
            return {
                "root": target,
                "summary": final_summary,
                "run": final_run,
                "sizes": sizes,
                "failure": failure,
                "terminal": terminal,
                "external": final,
            }
        if finding_complete_flip:
            assert status == 2 and captured[0]["canonical_complete"] is False
            budget.complete_b2.assert_not_called()
            terminal = c.validate_b2_terminal(
                c.strict_json((target / "terminal.json").read_bytes())
            )
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            primary = (
                model["stop_code"]
                if model.get("invalid_checkpoint")
                else "b2_final_finding_manifest_binding"
            )
            assert terminal["result"] == "invalid"
            assert terminal["settlement"] == "quarantined"
            assert (
                terminal["primary_safe_code"] == failure["primary_safe_code"] == primary
            )
            assert (
                terminal["finalization_safe_code"]
                == failure["finalization_safe_code"]
                == "b2_final_finding_manifest_binding"
            )
            assert failure["finalization_failures"] == [
                {
                    "phase": "b2_failure_canonical_incomplete",
                    "safe_code": "b2_final_finding_manifest_binding",
                }
            ], failure["finalization_failures"]
            final = c.mapping(
                c.sequence(
                    c.mapping(c.strict_json(external_path.read_bytes()))["runs"]
                )[0]
            )
            assert final["status"] == "quarantined"
            assert final["counts_complete"] is False
            assert c.mapping(final["completion"])["observed"] is None
            assert final["reserved"] == c.B2_SUITE_CONTRACT.limits
            physical = c.b2_final_inventory(target, bundle, synchronize=True)
            manifest = c.mapping(
                c.strict_json((target / "final-evidence.json").read_bytes())
            )
            assert manifest["files"] == physical
            assert len(physical) == expected_physical - 1
            final_summary = c.validate_summary(
                c.strict_json((target / "summary.json").read_bytes()),
                c.B2_SUITE_CONTRACT,
            )
            final_run = c.validate_run(
                c.strict_json((target / "run.json").read_bytes()), c.B2_SUITE_CONTRACT
            )
            c.validate_b2_record_sizes(final_run, final_summary)
            return {"root": target, "summary": final_summary, "run": final_run}
        if suite.b2u and (invalid_mode is not None or decode_failure):
            assert invalid_mode is None or not decode_failure
            invalid_mode = "decode" if decode_failure else invalid_mode
            assert invalid_mode in (
                "hash",
                "missing",
                "duplicate",
                "overlap",
                "deadline",
                "settlement",
                "decode",
            )
            assert decode_fault_observed is decode_failure
            assert not unexpected and model.get("stopped_case") is None
            assert scan_failure_after is None and terminal_failure is None
            assert status == 2, (
                status,
                captured[0]["b2_primary_safe_code"],
                captured[0]["b2_finalization_safe_code"],
            )
            if invalid_mode == "settlement":
                budget.complete_b2u.assert_called_once()
            else:
                budget.complete_b2u.assert_not_called()
            budget.complete_b2.assert_not_called()
            terminal = c.validate_b2u_terminal(
                c.strict_json((target / "terminal.json").read_bytes())
            )
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            assert (
                terminal["result"] == "invalid"
                and terminal["settlement"] == "quarantined"
            )
            assert terminal["primary_safe_code"] == failure["primary_safe_code"] is None
            assert (
                terminal["finalization_safe_code"]
                == failure["finalization_safe_code"]
                is not None
            )
            external_value = c.mapping(c.strict_json(external_path.read_bytes()))
            final = c.mapping(c.sequence(external_value["runs"])[0])
            completion = c.mapping(final["completion"])
            assert (
                external_value["blocked"] is True and final["status"] == "quarantined"
            )
            assert (
                completion["completion_kind"] == "none"
                and final["reserved"] == suite.limits
            )
            assert final["counts_complete"] is (
                invalid_mode in ("overlap", "settlement")
            )
            for field in c.BUDGET_FIELDS:
                assert c.integer(
                    c.mapping(final["conservative_consumption"])[field]
                ) >= c.integer(c.mapping(final["observed"])[field])
            assert 0 < expected_physical <= 12000
            assert (
                sum(path.is_file() for path in target.rglob("*")) == expected_physical
            )
            physical = {}
            if invalid_mode == "deadline":
                assert (
                    completion["final_manifest_ref"]
                    is completion["final_manifest_sha256"]
                    is None
                )
                late_failure = c.mapping(
                    c.strict_json((target / "failure-finalization.json").read_bytes())
                )
                assert (
                    late_failure["result"] == "invalid"
                    and late_failure["final_inventory_complete"] is False
                )
                previous = c.validate_b2u_terminal(
                    c.strict_json(
                        (
                            target / "terminal-before-finalization-failure.json"
                        ).read_bytes()
                    )
                )
                assert previous["result"] == "invalid"
                assert previous["primary_safe_code"] is None
                assert (
                    previous["finalization_safe_code"]
                    == terminal["finalization_safe_code"]
                )
                assert not (target / "final-evidence.json").exists()
            else:
                manifest = c.mapping(
                    c.strict_json((target / "final-evidence.json").read_bytes())
                )
                physical = c.b2u_final_inventory(
                    target,
                    bundle,
                    synchronize=True,
                    deadline=cast(float, captured[0]["final_scan_started"]) + 120.0,
                )
                assert (
                    manifest["files"] == physical
                    and len(physical) == expected_physical - 1
                )
                assert completion["final_manifest_sha256"] == c.sha256(
                    (target / "final-evidence.json").read_bytes()
                )
            records_available = invalid_mode not in ("overlap", "deadline")
            assert (target / "summary.json").is_file() is records_available
            assert (target / "run.json").is_file() is records_available
            if records_available:
                final_summary = c.validate_summary(
                    c.strict_json((target / "summary.json").read_bytes()), suite
                )
                final_run = c.validate_run(
                    c.strict_json((target / "run.json").read_bytes()), suite
                )
                sizes = c.validate_b2u_record_sizes(final_run, final_summary)
                assert terminal["summary_sha256"] == c.sha256(
                    (target / "summary.json").read_bytes()
                )
                assert terminal["run_sha256"] == c.sha256(
                    (target / "run.json").read_bytes()
                )
                for result in c.sequence(final_summary["b2u_results"]):
                    commands = [
                        c.mapping(command)
                        for stage in c.sequence(c.mapping(result)["stages"])
                        for command in c.sequence(c.mapping(stage)["actual_exits"])
                    ]
                    assert len(commands) == 25
                    assert all(
                        command["not_started"] is False
                        and command["exit"] is not None
                        and command["signal"] is None
                        for command in commands
                    )
            else:
                assert terminal["run_sha256"] is terminal["summary_sha256"] is None
            if decode_failure:
                assert decode_path.read_bytes() == decode_raw
                assert records_available
                return {
                    "root": target,
                    "failure": failure,
                    "terminal": terminal,
                    "summary": final_summary,
                    "run": final_run,
                    "sizes": sizes,
                    "decode_raw": decode_raw,
                    "external": final,
                }
            return {
                "root": target,
                "failure": failure,
                "terminal": terminal,
                "external": final,
                "physical": physical,
            }
        if invalid_mode is not None:
            assert invalid_mode in (
                "hash",
                "missing",
                "duplicate",
                "overlap",
                "deadline",
                "settlement",
            )
            assert (
                not decode_failure
                and scan_failure_after is None
                and terminal_failure is None
            )
            assert not unexpected and model.get("stopped_case") is None
            assert status == 2
            if invalid_mode == "settlement":
                budget.complete_b2.assert_called_once()
            else:
                budget.complete_b2.assert_not_called()
            terminal = c.validate_b2_terminal(
                c.strict_json((target / "terminal.json").read_bytes())
            )
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            assert (
                terminal["result"] == "invalid"
                and terminal["settlement"] == "quarantined"
            )
            external_value = c.mapping(c.strict_json(external_path.read_bytes()))
            final = c.mapping(c.sequence(external_value["runs"])[0])
            completion = c.mapping(final["completion"])
            assert (
                external_value["blocked"] is True and final["status"] == "quarantined"
            )
            assert (
                completion["completion_kind"] == "none"
                and final["reserved"] == c.B2_SUITE_CONTRACT.limits
            )
            assert final["counts_complete"] is (
                invalid_mode in ("overlap", "settlement")
            )
            for field in c.BUDGET_FIELDS:
                assert c.integer(
                    c.mapping(final["conservative_consumption"])[field]
                ) >= c.integer(c.mapping(final["observed"])[field])
            physical = c.b2_final_inventory(target, bundle, synchronize=True)
            assert 0 < expected_physical <= 12000
            assert (
                sum(path.is_file() for path in target.rglob("*")) == expected_physical
            )
            manifest = c.mapping(
                c.strict_json((target / "final-evidence.json").read_bytes())
            )
            assert len(physical) == expected_physical - 1
            if invalid_mode == "deadline":
                assert (
                    completion["final_manifest_ref"]
                    is completion["final_manifest_sha256"]
                    is None
                )
                late_failure = c.mapping(
                    c.strict_json((target / "failure-finalization.json").read_bytes())
                )
                assert (
                    late_failure["result"] == "invalid"
                    and late_failure["final_inventory_complete"] is False
                )
                assert manifest["files"] != physical
                previous = target / "terminal-before-finalization-failure.json"
                assert c.mapping(c.mapping(manifest["files"])["terminal.json"])[
                    "sha256"
                ] == c.sha256(previous.read_bytes())
            else:
                assert manifest["files"] == physical
                assert completion["final_manifest_sha256"] == c.sha256(
                    (target / "final-evidence.json").read_bytes()
                )
            records_available = invalid_mode not in ("overlap", "deadline")
            assert (target / "summary.json").is_file() is records_available
            assert (target / "run.json").is_file() is records_available
            if records_available:
                final_summary = c.validate_summary(
                    c.strict_json((target / "summary.json").read_bytes()),
                    c.B2_SUITE_CONTRACT,
                )
                final_run = c.validate_run(
                    c.strict_json((target / "run.json").read_bytes()),
                    c.B2_SUITE_CONTRACT,
                )
                c.validate_b2_record_sizes(final_run, final_summary)
                assert terminal["summary_sha256"] == c.sha256(
                    (target / "summary.json").read_bytes()
                )
                assert terminal["run_sha256"] == c.sha256(
                    (target / "run.json").read_bytes()
                )
            else:
                assert terminal["run_sha256"] is terminal["summary_sha256"] is None
            return {
                "root": target,
                "failure": failure,
                "terminal": terminal,
                "external": final,
                "physical": physical,
            }
        if decode_failure:
            assert decode_fault_observed and status == 2
            assert not captured[0]["canonical_complete"]
            budget.complete_b2.assert_not_called()
            terminal = c.validate_b2_terminal(
                c.strict_json((target / "terminal.json").read_bytes())
            )
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            assert (
                terminal["result"] == "invalid"
                and terminal["settlement"] == "quarantined"
            )
            assert (
                failure["primary_safe_code"]
                == failure["finalization_safe_code"]
                == "malformed_json"
            )
            assert failure["finalization_failures"] == [
                {
                    "phase": "b2_failure_canonical_incomplete",
                    "safe_code": "malformed_json",
                },
            ]
            final_summary = c.validate_summary(
                c.strict_json((target / "summary.json").read_bytes()),
                c.B2_SUITE_CONTRACT,
            )
            final_run = c.validate_run(
                c.strict_json((target / "run.json").read_bytes()), c.B2_SUITE_CONTRACT
            )
            sizes = c.validate_b2_record_sizes(final_run, final_summary)
            physical = c.b2_final_inventory(target, bundle, synchronize=True)
            manifest = c.mapping(
                c.strict_json((target / "final-evidence.json").read_bytes())
            )
            assert (
                manifest["files"] == physical and len(physical) == expected_physical - 1
            )
            assert (
                sum(path.is_file() for path in target.rglob("*")) == expected_physical
            )
            assert decode_path.read_bytes() == decode_raw
            final = c.mapping(
                c.sequence(
                    c.mapping(c.strict_json(external_path.read_bytes()))["runs"]
                )[0]
            )
            completion = c.mapping(final["completion"])
            assert (
                final["status"] == "quarantined"
                and completion["completion_kind"] == "none"
            )
            assert completion["observed"] is None and final["counts_complete"] is False
            assert completion["final_manifest_sha256"] == c.sha256(
                (target / "final-evidence.json").read_bytes()
            )
            return {
                "summary": final_summary,
                "run": final_run,
                "root": target,
                "sizes": sizes,
                "failure": failure,
                "decode_raw": decode_raw,
            }
        if scan_failure_after is not None:
            assert status == 2 and not captured[0]["canonical_complete"], (
                status,
                captured[0]["b2_primary_safe_code"],
                captured[0]["b2_finalization_safe_code"],
            )
            assert snapshot_reads == scan_failure_after
            (
                budget.complete_b2u if suite.b2u else budget.complete_b2
            ).assert_not_called()
            assert budget.quarantine.call_count == 2
            terminal = (
                c.validate_b2u_terminal if suite.b2u else c.validate_b2_terminal
            )(c.strict_json((target / "terminal.json").read_bytes()))
            assert (
                terminal["result"] == "invalid"
                and terminal["settlement"] == "quarantined"
            )
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            assert failure["primary_safe_code"] == (
                None if suite.b2u else "unit_final_scan"
            )
            assert failure["finalization_safe_code"] == "unit_final_scan"
            assert failure["finalization_failures"] == [
                *(
                    [
                        {
                            "phase": "b2u_final_evidence_incomplete",
                            "safe_code": "unit_final_scan",
                        }
                    ]
                    if suite.b2u
                    else []
                ),
                {
                    "phase": "b2_failure_canonical_incomplete",
                    "safe_code": "unit_final_scan",
                },
            ], failure["finalization_failures"]
            final_summary = c.validate_summary(
                c.strict_json((target / "summary.json").read_bytes()),
                suite,
            )
            final_run = c.validate_run(
                c.strict_json((target / "run.json").read_bytes()),
                suite,
            )
            sizes = (
                c.validate_b2u_record_sizes if suite.b2u else c.validate_b2_record_sizes
            )(final_run, final_summary)
            retained_snapshots = [
                c.mapping(item)
                for reference in captured[0]["b2_manifest_refs"].values()
                for item in captured[0]["all_artifacts"][
                    reference["sequence_start"] : reference["sequence_end"]
                ]
                if c.mapping(item)["completeness"] != "complete"
                or c.mapping(item)["check"] == "match"
            ]
            physical = (
                c.b2u_final_inventory(
                    target,
                    bundle,
                    synchronize=True,
                    deadline=cast(float, captured[0]["final_scan_started"]) + 120.0,
                )
                if suite.b2u
                else c.b2_final_inventory(target, bundle, synchronize=True)
            )
            manifest = c.mapping(
                c.strict_json((target / "final-evidence.json").read_bytes())
            )
            assert manifest["files"] == physical and len(physical) == 11999
            assert sum(path.is_file() for path in target.rglob("*")) == 12000
            final = c.mapping(
                c.sequence(
                    c.mapping(c.strict_json(external_path.read_bytes()))["runs"]
                )[0]
            )
            completion = c.mapping(final["completion"])
            assert (
                final["status"] == "quarantined"
                and completion["completion_kind"] == "none"
            )
            assert completion["observed"] is None and final["counts_complete"] is False
            assert completion["final_manifest_sha256"] == c.sha256(
                (target / "final-evidence.json").read_bytes()
            )
            return {
                "summary": final_summary,
                "run": final_run,
                "root": target,
                "sizes": sizes,
                "retained_snapshots": retained_snapshots,
            }
        stopped_case = model.get("stopped_case")
        invalid_checkpoint = model.get("invalid_checkpoint", False)
        pending_exit = model.get("pending_exit", False)
        if unexpected or stopped_case is not None:
            assert not (stopped_case is not None and terminal_failure is not None)
            assert status == (
                2 if terminal_failure or invalid_checkpoint or pending_exit else 1
            )
            assert captured[0]["canonical_complete"] is (not pending_exit)
            assert terminal_fault_observed is (terminal_failure is not None)
            budget.complete_b2.assert_not_called()
            terminal = c.validate_b2_terminal(
                c.strict_json((target / "terminal.json").read_bytes())
            )
            assert terminal["result"] == (
                "invalid"
                if terminal_failure or invalid_checkpoint or pending_exit
                else "valid_fail"
            )
            assert terminal["settlement"] == "quarantined"
            failure = c.mapping(c.strict_json((target / "failure.json").read_bytes()))
            assert failure["primary_safe_code"] == (
                model["stop_code"] if stopped_case is not None else expected_primary
            )
            assert failure["finalization_safe_code"] == (
                "b2_failure_terminal_incomplete"
                if terminal_failure
                else "malformed_json"
                if pending_exit
                else None
            )
            if pending_exit:
                assert failure["finalization_failures"] == [
                    {
                        "phase": "b2_failure_canonical_incomplete",
                        "safe_code": "malformed_json",
                    }
                ], failure["finalization_failures"]
            assert terminal["primary_safe_code"] == failure["primary_safe_code"]
            assert (
                terminal["finalization_safe_code"] == failure["finalization_safe_code"]
            )
            if terminal_failure:
                previous = c.validate_b2_terminal(
                    c.strict_json(
                        (target / "terminal-before-write-failure.json").read_bytes()
                    )
                )
                assert previous["result"] == "valid_fail"
                assert previous["primary_safe_code"] == failure["primary_safe_code"]
                assert previous["finalization_safe_code"] is None
                assert failure["finalization_failures"] == [
                    {
                        "phase": "b2_failure_terminal_incomplete",
                        "safe_code": "b2_failure_terminal_incomplete",
                    }
                ]
            final_summary = c.validate_summary(
                c.strict_json((target / "summary.json").read_bytes()),
                c.B2_SUITE_CONTRACT,
            )
            final_run = c.validate_run(
                c.strict_json((target / "run.json").read_bytes()), c.B2_SUITE_CONTRACT
            )
            sizes = c.validate_b2_record_sizes(final_run, final_summary)
            physical = c.b2_final_inventory(target, bundle, synchronize=True)
            manifest = c.mapping(
                c.strict_json((target / "final-evidence.json").read_bytes())
            )
            assert 0 < expected_physical <= 12000
            assert (
                manifest["files"] == physical and len(physical) == expected_physical - 1
            )
            assert (
                sum(path.is_file() for path in target.rglob("*")) == expected_physical
            )
            final = c.mapping(
                c.sequence(
                    c.mapping(c.strict_json(external_path.read_bytes()))["runs"]
                )[0]
            )
            completion = c.mapping(final["completion"])
            assert (
                final["status"] == "quarantined"
                and completion["completion_kind"] == "none"
            )
            assert completion["final_manifest_sha256"] == c.sha256(
                (target / "final-evidence.json").read_bytes()
            )
            assert len(captured[0]["snapshot_ranges"]) == (
                len(records) if stopped_case else 176
            )
            assert len(captured[0]["b2_manifest_refs"]) == (
                sum(name.startswith("B2") for name in records) if stopped_case else 115
            )
            expected_cases = (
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
                "C5C",
                *(
                    c.B2_CASES[: c.B2_CASES.index(stopped_case) + 1]
                    if stopped_case
                    else c.B2_CASES
                ),
            )
            assert tuple(captured[0]["created_names"]) == expected_cases
            assert len(captured[0]["lifetime_records"]) == len(expected_cases)
            if stopped_case:
                if pending_exit:
                    assert completion["observed"] is None
                    assert final["unknown_totals"] == list(c.BUDGET_FIELDS)
                    assert final["reserved"] == c.B2_SUITE_CONTRACT.limits
                else:
                    assert completion["observed"] == final["observed"]
                assert final["counts_complete"] is (not pending_exit)
            return {
                "summary": final_summary,
                "run": final_run,
                "root": target,
                "sizes": sizes,
            }
        assert captured[0]["canonical_complete"] is True and status == 0, (
            status,
            captured[0]["b2_primary_safe_code"],
            captured[0]["b2_finalization_safe_code"],
        )
        assert len(captured[0]["snapshot_ranges"]) == len(suite.checkpoint_ids)
        assert len(captured[0]["b2_manifest_refs"]) == len(key_checkpoints)
        assert len(captured[0]["lifetime_records"]) == 11 + len(key_cases)
        assert 0 < expected_physical <= 12000
        assert sum(path.is_file() for path in target.rglob("*")) == expected_physical
        (budget.complete_b2u if suite.b2u else budget.complete_b2).assert_called_once()
        final = c.mapping(
            c.sequence(c.mapping(c.strict_json(external_path.read_bytes()))["runs"])[0]
        )
        assert (
            final["status"] == "verified_complete"
            and final["completion_kind"] == "hazards_excluded"
        )
        physical = {
            path.relative_to(target).as_posix(): c.sha256(path.read_bytes())
            for path in target.rglob("*")
            if path.is_file() and path.name != "final-evidence.json"
        }
        assert (
            final["final_evidence"] == physical
            and len(physical) == expected_physical - 1
        )
        final_summary = c.mapping(c.strict_json((target / "summary.json").read_bytes()))
        final_run = c.mapping(c.strict_json((target / "run.json").read_bytes()))
        sizes = (
            c.validate_b2u_record_sizes if suite.b2u else c.validate_b2_record_sizes
        )(final_run, final_summary)
        assert sizes["nonartifact_nodes"] <= 20000 and sizes["combined_nodes"] <= 88000
        return {
            "summary": final_summary,
            "run": final_run,
            "root": target,
            "sizes": sizes,
        }

    def test_real_normal_worker_seals_reach_final_scan_and_durable_settlement_first(
        self,
    ) -> None:
        import contract as c

        source = Path(__file__).resolve().parents[1]
        sources = c.source_inventory(source, c.B2_SUITE_CONTRACT)
        for model in B2PhysicalSettlementTests().physical_model(source_hashes=sources):
            self.prepare_originals(model, hazards=True, scale=False)
            B2WorkerParentFlowTests().exercise("B2M", model=model)
            expected_physical = (
                sum(path.is_file() for path in model["evidence"].rglob("*")) + 5
            )
            self.assertLessEqual(expected_physical, 12000)
            actual = self.exercise_finalization(
                model, expected_physical=expected_physical
            )
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((actual["root"] / name).read_bytes()), digest)
            self.assertEqual(
                len(
                    [
                        name
                        for name in model["upstream_original_hashes"]
                        if name.startswith("checkpoints/B2M")
                        and name.endswith("/manifest.json")
                    ]
                ),
                21,
            )
            self.assertEqual(actual["run"]["proof_completion"], "complete")

    def test_all_five_real_worker_chains_preserve_hazards_through_settlement(
        self,
    ) -> None:
        import contract as c

        source = Path(__file__).resolve().parents[1]
        sources = c.source_inventory(source, c.B2_SUITE_CONTRACT)
        for model in B2PhysicalSettlementTests().physical_model(source_hashes=sources):
            self.prepare_originals(model, hazards=True, scale=False)
            for case in c.B2_CASES:
                B2WorkerParentFlowTests().exercise(case, model=model)
            expected_physical = (
                sum(path.is_file() for path in model["evidence"].rglob("*")) + 5
            )
            self.assertLessEqual(expected_physical, 12000)
            actual = self.exercise_finalization(
                model, expected_physical=expected_physical
            )
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((actual["root"] / name).read_bytes()), digest)
            self.assertEqual(
                len(
                    [
                        name
                        for name in model["upstream_original_hashes"]
                        if name.startswith("checkpoints/B2")
                        and name.endswith("/manifest.json")
                    ]
                ),
                115,
            )
            findings = [
                c.mapping(item)
                for path in actual["root"].glob("checkpoints/B2*/findings.json")
                for item in c.sequence(
                    c.mapping(c.strict_json(path.read_bytes()))["findings"]
                )
            ]
            self.assertEqual({item["channel"] for item in findings}, {"HS", "HE"})
            self.assertTrue(all(item["expected"] is True for item in findings))
            self.assertEqual(actual["run"]["proof_completion"], "complete")
            self.assertEqual(
                actual["run"]["operation_admissibility"], "exclusions_required"
            )

    def test_pending_output_exit_reaches_full_failure_finalization_first(
        self, *, case: str = "B2M", scale: bool = False
    ) -> None:
        import contract as c
        from isolation import write_private

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2_SUITE_CONTRACT
        )
        for model in B2PhysicalSettlementTests().physical_model(source_hashes=sources):
            pending_stage = "E" if scale else "N"
            self.prepare_originals(
                model, hazards=True, scale=scale, finalization_failure=scale
            )
            B2WorkerParentFlowTests().exercise(
                case, pending_exit=True, pending_stage=pending_stage, model=model
            )
            physical = sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
            if scale:
                # G17AD scale uses bound snapshots and compact manifests.
                # Only this unit fixture's clear padding adjusts for replacing
                # the modeled final case with real worker/parent originals.
                padding = sorted(
                    (model["evidence"] / "Q0/outputs").glob("padding-*.txt")
                )
                excess = max(0, physical - 12000)
                assert excess <= len(padding)
                for path in padding[:excess]:
                    assert path.resolve(strict=True).is_relative_to(
                        model["root"].resolve(strict=True)
                    )
                    assert path.read_bytes() == b"independent clear original\n"
                    path.unlink()
                physical -= excess
                for index in range(12000 - physical):
                    write_private(
                        model["evidence"]
                        / "Q0/outputs"
                        / ("pending-padding-" + str(index) + ".txt"),
                        b"independent clear original",
                    )
                physical = 12000
            actual = self.exercise_finalization(model, expected_physical=physical)
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((actual["root"] / name).read_bytes()), digest)
            result = c.mapping(
                c.sequence(actual["summary"]["b2_results"])[c.B2_CASES.index(case)]
            )
            stages = [c.mapping(item) for item in c.sequence(result["stages"])]
            self.assertEqual(
                [item["validity"] for item in stages],
                [*["valid"] * (len(stages) - 1), "invalid"]
                if scale
                else [
                    "valid",
                    "invalid",
                    *["not_started"] * (len(c.B2_STAGES[case]) - 2),
                ],
            )
            unknown_stage = stages[-1] if scale else stages[1]
            unknown = c.mapping(c.sequence(unknown_stage["actual_exits"])[-1])
            self.assertEqual(unknown["command_id"], case + "_" + pending_stage + "_05")
            self.assertIs(unknown["not_started"], False)
            self.assertIsNone(unknown["exit"])
            self.assertIsNone(unknown["signal"])
            self.assertEqual(
                actual["summary"]["primary_safe_code"], "unowned_trace_event"
            )
            self.assertEqual(
                actual["summary"]["finalization_safe_code"], "malformed_json"
            )
            self.assertEqual(
                (
                    actual["root"]
                    / case
                    / "outputs/capture"
                    / pending_stage
                    / "output.stdout"
                ).read_bytes(),
                b"",
            )

    def test_pending_hazard_exits_preserve_controls_through_quarantine(self) -> None:
        for case in ("B2S", "B2H"):
            with self.subTest(case=case):
                self.test_pending_output_exit_reaches_full_failure_finalization_first(
                    case=case
                )

    def test_full_scale_pending_exit_retains_12000_physical_files(self) -> None:
        self.test_pending_output_exit_reaches_full_failure_finalization_first(
            case="B2H", scale=True
        )

    def test_invalid_bootstrap_checkpoint_retains_complete_failure_finalization(
        self,
    ) -> None:
        # G17AD 8.1: invalid evidence cannot become a complete finding manifest.
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2_SUITE_CONTRACT
        )
        for model in B2PhysicalSettlementTests().physical_model(source_hashes=sources):
            self.prepare_originals(model, hazards=True, scale=False)
            B2WorkerParentFlowTests().exercise(
                "B2M", invalid_bootstrap=True, model=model
            )
            expected_physical = (
                sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
            )
            actual = self.exercise_finalization(
                model, expected_physical=expected_physical
            )
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((actual["root"] / name).read_bytes()), digest)
            selected = c.mapping(c.sequence(actual["summary"]["b2_results"])[0])
            self.assertEqual(selected["validity"], "invalid")
            self.assertEqual(selected["proof_result"], "invalid")
            self.assertEqual(selected["admissibility"], "blocked")
            self.assertIsNone(selected["observed_counts"])
            references = [
                c.mapping(item)
                for stage in c.sequence(selected["stages"])
                for item in c.sequence(c.mapping(stage)["checkpoint_refs"])
            ]
            self.assertEqual(len(references), 8)
            self.assertEqual(
                [item["complete"] for item in references], [True] * 7 + [False]
            )
            manifest = c.validate_b2_finding_manifest(
                c.strict_json(
                    (actual["root"] / "checkpoints/B2M_B_07/findings.json").read_bytes()
                )
            )
            self.assertFalse(manifest["complete"])
            self.assertEqual(manifest["findings"], [])
            failure = c.mapping(
                c.strict_json((actual["root"] / "failure.json").read_bytes())
            )
            self.assertEqual(
                failure["primary_safe_code"], "b2_bootstrap_configuration_value"
            )
            self.assertIsNone(failure["finalization_safe_code"])
            self.assertEqual(failure["finalization_failures"], [])

    def test_finding_completeness_cannot_be_flipped_for_valid_or_invalid_checkpoint(
        self,
    ) -> None:
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2_SUITE_CONTRACT
        )
        for invalid in (False, True):
            with self.subTest(invalid_checkpoint=invalid):
                for model in B2PhysicalSettlementTests().physical_model(
                    source_hashes=sources
                ):
                    self.prepare_originals(model, hazards=True, scale=False)
                    B2WorkerParentFlowTests().exercise(
                        "B2M", invalid_bootstrap=invalid, model=model
                    )
                    expected_physical = (
                        sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
                    )
                    actual = self.exercise_finalization(
                        model,
                        finding_complete_flip=True,
                        expected_physical=expected_physical,
                    )
                    changed = "checkpoints/B2M_B_07/findings.json"
                    for name, digest in model["upstream_original_hashes"].items():
                        self.assertEqual(
                            c.sha256((model["evidence"] / name).read_bytes()), digest
                        )
                        if name != changed:
                            self.assertEqual(
                                c.sha256((actual["root"] / name).read_bytes()), digest
                            )
                    retained = c.validate_b2_finding_manifest(
                        c.strict_json((actual["root"] / changed).read_bytes())
                    )
                    self.assertIs(retained["complete"], invalid)
                    self.assertNotEqual(
                        c.sha256((actual["root"] / changed).read_bytes()),
                        model["upstream_original_hashes"][changed],
                    )
                    if not invalid:
                        for mutation in (
                            "later_pass",
                            "partial_exit",
                            "operation_cause",
                            "different_final_cause",
                            "missing_binding",
                        ):
                            with self.subTest(summary_mutation=mutation):
                                document = c.mapping(
                                    c.strict_json(c.encode(actual["summary"]))
                                )
                                results = c.sequence(document["b2_results"])
                                first = c.mapping(results[0])
                                stages = c.sequence(first["stages"])
                                last_stage = c.mapping(stages[-1])
                                if mutation == "later_pass":
                                    results[1] = c.sequence(
                                        B2SummaryTests().summary()["b2_results"]
                                    )[1]
                                elif mutation == "partial_exit":
                                    row = c.mapping(
                                        c.sequence(last_stage["actual_exits"])[-1]
                                    )
                                    row.update(
                                        {
                                            "exit": None,
                                            "signal": None,
                                            "not_started": True,
                                        }
                                    )
                                elif mutation == "operation_cause":
                                    first["primary_safe_code"] = "b2_command_exit"
                                    c.mapping(stages[0])["primary_safe_code"] = (
                                        "b2_command_exit"
                                    )
                                elif mutation == "different_final_cause":
                                    document["primary_safe_code"] = "different_cause"
                                else:
                                    last_stage["before_state"] = None
                                with self.assertRaises(c.Invalid):
                                    c.validate_summary(document, c.B2_SUITE_CONTRACT)

    def exercise_interruption(self, case: str) -> None:
        # A completely observed exit-7 control separately remains valid_fail.
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2_SUITE_CONTRACT
        )
        for model in B2PhysicalSettlementTests().physical_model(source_hashes=sources):
            self.prepare_originals(model, hazards=True, scale=False)
            for previous in c.B2_CASES[: c.B2_CASES.index(case)]:
                B2WorkerParentFlowTests().exercise(previous, model=model)
            B2WorkerParentFlowTests().exercise(case, failing=True, model=model)
            expected_physical = (
                sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
            )
            actual = self.exercise_finalization(
                model, expected_physical=expected_physical
            )
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((actual["root"] / name).read_bytes()), digest)
            results = [
                c.mapping(item) for item in c.sequence(actual["summary"]["b2_results"])
            ]
            selected = results[c.B2_CASES.index(case)]
            self.assertEqual(selected["case_id"], case)
            self.assertEqual(selected["proof_result"], "valid_fail")
            self.assertEqual(c.mapping(selected["observed_counts"])["received"], 4)
            self.assertEqual(c.mapping(selected["observed_counts"])["effects"], 1)
            exits = [
                c.mapping(item)
                for stage in c.sequence(selected["stages"])
                for item in c.sequence(c.mapping(stage)["actual_exits"])
            ]
            self.assertEqual(
                [item["not_started"] for item in exits], [False] * 16 + [True] * 4
            )
            self.assertEqual(
                exits[15],
                {
                    "command_id": case + "_R_01",
                    "exit": 7,
                    "signal": None,
                    "not_started": False,
                },
            )
            for result in results[c.B2_CASES.index(case) + 1 :]:
                self.assertIsNone(result["observed_counts"])
                self.assertTrue(
                    all(
                        c.mapping(item)["not_started"] is True
                        for stage in c.sequence(result["stages"])
                        for item in c.sequence(c.mapping(stage)["actual_exits"])
                    )
                )

            findings = [
                c.mapping(item)
                for path in actual["root"].glob("checkpoints/B2*/findings.json")
                for item in c.sequence(
                    c.mapping(c.strict_json(path.read_bytes()))["findings"]
                )
            ]
            self.assertEqual(
                {item["channel"] for item in findings},
                {"HS"} if case == "B2S" else set(),
            )
            self.assertTrue(all(item["expected"] is True for item in findings))
            if case == "B2S":
                self.assertEqual(selected["omission"], "fail")
                self.assertEqual(selected["admissibility"], "forbidden")

    def test_real_normal_interruption_preserves_prefix_unstarted_suffix_and_quarantine_first(
        self,
    ) -> None:
        self.exercise_interruption("B2M")

    def test_real_hazard_interruption_preserves_history_and_stops_the_remaining_graph(
        self,
    ) -> None:
        self.exercise_interruption("B2S")

    def test_bounded_finalization_fixture_preserves_full_graph_before_fault_matrix(
        self,
    ) -> None:
        import contract as c

        for model in B2PhysicalSettlementTests().physical_model():
            self.prepare_originals(model, hazards=True, scale=False)
            expected_physical = (
                sum(path.is_file() for path in model["evidence"].rglob("*")) + 5
            )
            self.assertLess(expected_physical, 12000)
            actual = self.exercise_finalization(
                model, expected_physical=expected_physical
            )
            results = [
                c.mapping(item) for item in c.sequence(actual["summary"]["b2_results"])
            ]
            self.assertEqual(
                sum(
                    c.integer(c.mapping(item["observed_counts"])["received"])
                    for item in results
                ),
                22,
            )
            self.assertEqual(
                sum(
                    c.integer(c.mapping(item["observed_counts"])["effects"])
                    for item in results
                ),
                5,
            )
            self.assertEqual(actual["run"]["proof_completion"], "complete")

    def test_final_scan_normal_leak_cannot_leave_the_affected_case_admissible(
        self,
    ) -> None:
        import contract as c
        from isolation import write_private

        # G17AD 8.1 requires valid_fail/quarantine for a fully observed normal
        # leak; a forbidden case cannot retain an omission-pass disposition.
        for model in B2PhysicalSettlementTests().physical_model():
            self.prepare_originals(model, hazards=True, scale=False)
            path = model["evidence"] / "B2M/outputs/work/final-observation.txt"
            raw = model["channels_by_case"]["B2M"]["G"].encode()
            write_private(path, raw)
            expected_physical = (
                sum(item.is_file() for item in model["evidence"].rglob("*")) + 6
            )
            actual = self.exercise_finalization(
                model,
                unexpected=True,
                expected_physical=expected_physical,
                expected_primary="canonical_lifecycle_forbidden_persistence",
            )
            self.assertEqual(
                (actual["root"] / path.relative_to(model["evidence"])).read_bytes(), raw
            )
            selected = c.mapping(c.sequence(actual["summary"]["b2_results"])[0])
            self.assertEqual(selected["case_id"], "B2M")
            failure = c.mapping(
                c.strict_json((actual["root"] / "failure.json").read_bytes())
            )
            retained = c.sequence(failure["retained_scan_findings"])
            self.assertEqual(len(retained), 1)
            manifest = c.validate_b2_finding_manifest(retained[0])
            self.assertIs(manifest["complete"], True)
            self.assertEqual(manifest["source_hashes"], model["sources"])
            self.assertEqual(manifest["checkpoint_id"], "B2M_R_05")
            self.assertEqual(
                manifest["originals_manifest_ref"],
                "checkpoints/B2M_R_05/manifest.json",
            )
            self.assertEqual(
                manifest["originals_manifest_sha256"],
                c.sha256(
                    (actual["root"] / "checkpoints/B2M_R_05/manifest.json").read_bytes()
                ),
            )
            # G17AD 8.1 retains both observations made by Scanner.text:
            # the raw ASCII hit and the UTF-8 decoded view of this same original.
            self.assertEqual(
                manifest["findings"],
                [
                    {
                        "case_id": "B2M",
                        "stage_id": "R",
                        "command_id": "B2M_R_05",
                        "channel": "G",
                        "artifact_ref": "B2M/outputs/work/final-observation.txt",
                        "artifact_sha256": c.sha256(raw),
                        "container_member": None,
                        "location_kind": kind,
                        "location": location,
                        "origin": "unexpected",
                        "origin_ref": None,
                        "expected": False,
                        "disposition": "forbidden_secret",
                    }
                    for kind, location in (
                        ("byte_offset", "|ascii:0|occurrence:0"),
                        (
                            "decoded_value",
                            "/@decode/utf-8|ascii:0|occurrence:1|field:/@decode/utf-8",
                        ),
                    )
                ],
            )
            self.assertEqual(selected["omission"], "fail")
            self.assertEqual(selected["admissibility"], "forbidden")
            self.assertEqual(selected["proof_result"], "valid_fail")
            results = [
                c.mapping(item) for item in c.sequence(actual["summary"]["b2_results"])
            ]
            self.assertEqual(
                sum(
                    c.integer(c.mapping(item["observed_counts"])["received"])
                    for item in results
                ),
                22,
            )
            self.assertEqual(
                sum(
                    c.integer(c.mapping(item["observed_counts"])["effects"])
                    for item in results
                ),
                5,
            )
            self.assertEqual(
                [item["proof_result"] for item in results[1:]],
                [
                    "normal_complete",
                    "hazard_control_complete",
                    "normal_complete",
                    "hazard_control_complete",
                ],
            )
            # The late-scan exception cannot authorize continuation after an
            # operation failure or without the complete sealed execution graph.
            for mutation in ("primary", "summary_primary", "exit", "manifest"):
                with self.subTest(mutation=mutation):
                    candidate = c.mapping(c.strict_json(c.encode(actual["summary"])))
                    case = c.mapping(c.sequence(candidate["b2_results"])[0])
                    stage = c.mapping(c.sequence(case["stages"])[-1])
                    if mutation == "primary":
                        case["primary_safe_code"] = stage["primary_safe_code"] = (
                            "b2_command_exit"
                        )
                    elif mutation == "summary_primary":
                        candidate["primary_safe_code"] = "b2_command_exit"
                    elif mutation == "exit":
                        c.mapping(c.sequence(stage["actual_exits"])[-1])["exit"] = 7
                    else:
                        c.sequence(stage["checkpoint_refs"]).pop()
                    with self.assertRaises(c.Invalid):
                        c.validate_summary(candidate, c.B2_SUITE_CONTRACT)

    def test_final_scan_cross_case_extra_channel_wrong_field_and_filename_fail_closed(
        self,
    ) -> None:
        import contract as c
        from isolation import write_private

        # G17AD 6/8.1 excludes only the exact own-case HS/HE fields. A
        # cross-case channel, another field or an artifact name is forbidden.
        for case, source_case, channel, location in (
            ("B2P", "B2S", "HS", "extra"),
            ("B2C", "B2C", "G", "extra"),
            ("B2S", "B2S", "HS", "field"),
            ("B2H", "B2H", "HE", "field"),
            ("B2H", "B2H", "HE", "filename"),
            ("B2M", "B2M", "G", "outer"),
            ("B2H", "B2H", "HE", "outer"),
        ):
            with self.subTest(case=case, channel=channel, location=location):
                for model in B2PhysicalSettlementTests().physical_model():
                    self.prepare_originals(model, hazards=True, scale=False)
                    originals = {
                        path.relative_to(model["evidence"]): path.read_bytes()
                        for path in (model["evidence"] / "checkpoints").glob(
                            "B2*/manifest.json"
                        )
                    }
                    canary = model["channels_by_case"][source_case][channel]
                    if location == "field":
                        path = (
                            model["evidence"] / case / "outputs/work/terraform.tfstate"
                        )
                        document = c.mapping(c.strict_json(path.read_bytes()))
                        resource = c.mapping(c.sequence(document["resources"])[0])
                        instance = c.mapping(c.sequence(resource["instances"])[0])
                        c.mapping(instance["attributes"])["name"] = canary
                        raw = c.encode(document)
                    elif location == "filename":
                        path = (
                            model["evidence"]
                            / case
                            / "outputs/work"
                            / (canary + ".txt")
                        )
                        raw = b"public bytes"
                    elif location == "outer":
                        path = model["evidence"] / case / "final-observation.txt"
                        raw = canary.encode()
                    else:
                        path = (
                            model["evidence"]
                            / case
                            / "outputs/work/final-observation.txt"
                        )
                        raw = canary.encode()
                    if location == "field":
                        # Mutate only this test-owned current-state original;
                        # the production exclusive-create writer stays unchanged.
                        path.write_bytes(raw)
                    else:
                        write_private(path, raw)
                    expected_physical = (
                        sum(item.is_file() for item in model["evidence"].rglob("*")) + 6
                    )
                    actual = self.exercise_finalization(
                        model,
                        unexpected=True,
                        expected_physical=expected_physical,
                        expected_primary="canonical_lifecycle_forbidden_persistence",
                    )
                    selected = c.mapping(
                        c.sequence(actual["summary"]["b2_results"])[
                            c.B2_CASES.index(case)
                        ]
                    )
                    self.assertEqual(
                        [
                            selected[key]
                            for key in (
                                "validity",
                                "omission",
                                "admissibility",
                                "proof_result",
                            )
                        ],
                        ["valid", "fail", "forbidden", "valid_fail"],
                    )
                    failure = c.mapping(
                        c.strict_json((actual["root"] / "failure.json").read_bytes())
                    )
                    manifests = c.sequence(failure["retained_scan_findings"])
                    self.assertEqual(len(manifests), 1)
                    manifest = c.validate_b2_finding_manifest(manifests[0])
                    self.assertIs(manifest["complete"], True)
                    self.assertEqual(manifest["source_hashes"], model["sources"])
                    self.assertEqual(manifest["case_id"], case)
                    self.assertEqual(
                        manifest["originals_manifest_sha256"],
                        c.sha256(
                            (
                                actual["root"]
                                / c.string(manifest["originals_manifest_ref"])
                            ).read_bytes()
                        ),
                    )
                    findings = [
                        c.mapping(item) for item in c.sequence(manifest["findings"])
                    ]
                    # File names are inspected once; JSON and plain-text bodies
                    # retain both raw and decoded hits in the frozen Scanner.
                    self.assertEqual(len(findings), 1 if location == "filename" else 2)
                    expected_channel = (
                        channel if case == source_case else source_case + "_" + channel
                    )
                    for finding in findings:
                        self.assertEqual(finding["channel"], expected_channel)
                        self.assertEqual(
                            finding["artifact_ref"],
                            path.relative_to(model["evidence"]).as_posix(),
                        )
                        self.assertEqual(finding["artifact_sha256"], c.sha256(raw))
                        self.assertEqual(finding["origin"], "unexpected")
                        self.assertIsNone(finding["origin_ref"])
                        self.assertIs(finding["expected"], False)
                        self.assertEqual(
                            finding["disposition"],
                            "forbidden_secret"
                            if channel == "G"
                            else "unexpected_hazard",
                        )
                    self.assertEqual(
                        {finding["location_kind"] for finding in findings},
                        {"byte_offset"}
                        if location == "filename"
                        else {"byte_offset", "json_pointer"}
                        if location == "field"
                        else {"byte_offset", "decoded_value"},
                    )
                    if location == "filename":
                        self.assertEqual(
                            findings[0]["location"],
                            "/@file_name|ascii:0|occurrence:0|field:/@file_name",
                        )
                    if location == "field":
                        for finding in findings:
                            self.assertTrue(
                                c.string(finding["location"]).endswith(
                                    "|field:/resources/0/instances/0/attributes/name"
                                )
                            )
                    self.assertEqual(
                        (
                            actual["root"] / path.relative_to(model["evidence"])
                        ).read_bytes(),
                        raw,
                    )
                    self.assertEqual(
                        {
                            relative: (actual["root"] / relative).read_bytes()
                            for relative in originals
                        },
                        originals,
                    )

    def test_bounded_finalization_envelope_failures_preserve_quarantine_and_causes(
        self,
    ) -> None:
        for mode in (
            "hash",
            "missing",
            "duplicate",
            "overlap",
            "deadline",
            "settlement",
        ):
            with self.subTest(mode=mode):
                self.exercise_envelope_failure(mode, scale=False)

    def test_full_scale_finalization_envelope_failures_preserve_all_originals(
        self,
    ) -> None:
        for mode in (
            "hash",
            "missing",
            "duplicate",
            "overlap",
            "deadline",
            "settlement",
        ):
            with self.subTest(mode=mode):
                self.exercise_envelope_failure(mode, scale=True)

    def test_full_scale_early_deadline_keeps_unscanned_suffix_bounded(self) -> None:
        self.exercise_envelope_failure("deadline", scale=True, early=True)

    def exercise_envelope_failure(
        self,
        mode: str,
        *,
        scale: bool,
        early: bool = False,
        configured_removal: bool = False,
        tamper: str = "state",
    ) -> None:
        import time
        from unittest.mock import patch

        import contract as c
        import run_proof as runner
        from artifact_scan import Scanner

        # G17AD 8.1 requires real finalization rejection, durable quarantine and
        # independent causes. Faults enter the actual decoder/hash/range/deadline/
        # ledger boundaries; no production guard or parser cap is replaced.
        new_files = {
            "hash": 6,
            "missing": 6,
            "duplicate": 6,
            "overlap": 4,
            "deadline": 6,
            "settlement": 8,
        }
        expected_codes = {
            "hash": (
                "snapshot_copy_changed",
                "snapshot_copy_changed",
                "b2_failure_canonical_incomplete",
            ),
            "missing": (
                "required_evidence_invalid",
                "b2_failure_canonical_incomplete",
                "b2_failure_canonical_incomplete",
            ),
            "duplicate": (
                "checkpoint_artifact_identity",
                "checkpoint_artifact_identity",
                "b2_failure_canonical_incomplete",
            ),
            "overlap": (
                "c5_summary_snapshot_range",
                "c5_summary_snapshot_range",
                "b2_failure_records_incomplete",
            ),
            "deadline": (
                "c5_canonical_deadline",
                "c5_canonical_deadline",
                "b2_failure_canonical_incomplete",
            ),
            "settlement": (
                "required_evidence_invalid",
                "b2_success_settlement_incomplete",
                "b2_success_settlement_incomplete",
            ),
        }
        suite = c.B2U_SUITE_CONTRACT if configured_removal else c.B2_SUITE_CONTRACT
        if configured_removal:
            # The shared deadline forbids a new physical inventory after expiry.
            new_files["deadline"] = 5
        assert tamper in ("state", "source", "plan", "epoch")
        assert tamper == "state" or configured_removal and mode == "hash" and not early
        if tamper == "epoch":
            expected_codes["hash"] = (
                "declared_input_changed",
                "declared_input_changed",
                "b2_failure_canonical_incomplete",
            )
        last = "B2UH_V_05" if configured_removal else "B2H_E_05"
        previous_checkpoint = "B2UH_V_04" if configured_removal else "B2H_E_04"
        for model in B2PhysicalSettlementTests().physical_model(b2u=configured_removal):
            self.prepare_originals(
                model,
                hazards=True,
                finalization_failure=True,
                scale=scale,
                modeled_cases=configured_removal and not scale,
                final_file_reservation=new_files[mode] - int(mode == "missing"),
            )
            target = model["root"] / "canonical"
            relative = (
                "checkpoints/LC0/outputs/work/main.tf"
                if early
                else "checkpoints/" + last + "/outputs/work/terraform.tfstate"
            )
            if tamper != "state":
                relative = {
                    "source": "checkpoints/B2UH_V_05/outputs/work/main.tf",
                    "plan": "checkpoints/B2UH_V_05/outputs/work/b2u-u-remove.tfplan",
                    "epoch": "B2UH/inputs/b2u-configuration-1.json",
                }[tamper]
            selected = target / relative
            source_manifest = model["evidence"] / "checkpoints" / last / "manifest.json"
            injected = mode in ("hash", "missing", "duplicate")
            if mode == "hash":
                (model["evidence"] / relative).write_bytes(
                    b"true\n" if tamper == "epoch" else b"changed private unit bytes"
                )
            elif mode == "missing":
                source_manifest.unlink()
            elif mode == "duplicate":
                record = c.mapping(c.strict_json(source_manifest.read_bytes()))
                c.sequence(record["artifacts"]).append(
                    c.sequence(record["artifacts"])[1]
                )
                source_manifest.write_bytes(c.encode(record))
            originals = {
                path.relative_to(model["evidence"]): c.sha256(path.read_bytes())
                for path in model["evidence"].rglob("*")
                if path.is_file()
            }
            expected_physical = len(originals) + new_files[mode]
            if scale:
                self.assertEqual(expected_physical, 12000)
            original_artifact = Scanner.artifact
            original_save = c.BudgetLedger.save
            original_projection = runner.c5_artifact_metadata

            def artifact(
                scanner: Scanner,
                path: Path,
                *,
                json_output: bool = False,
                wire_json: bool = False,
                selected_path: Path = selected,
                artifact_reader: Callable[..., c.Record] = original_artifact,
            ) -> c.Record:
                nonlocal injected
                if mode == "deadline" and path == selected_path and not injected:
                    injected = True
                    frame = sys._getframe()
                    while frame.f_code is not runner.main.__code__:
                        previous = frame.f_back
                        assert previous is not None
                        frame = previous
                    # Python 3.13 frame locals update the real shared start cell.
                    # A global clock mock would miss dataclass-bound factories.
                    frame.f_locals["final_scan_started"] = time.monotonic() - 121.0
                return artifact_reader(
                    scanner,
                    path,
                    json_output=json_output,
                    wire_json=wire_json,
                )

            def save(
                ledger: c.BudgetLedger,
                ledger_writer: Callable[[c.BudgetLedger], None] = original_save,
            ) -> None:
                nonlocal injected
                ledger_writer(ledger)
                if (
                    mode == "settlement"
                    and ledger.current is not None
                    and ledger.current["status"] == "verified_complete"
                    and not injected
                ):
                    injected = True
                    raise OSError("unit_success_publication_uncertainty")

            def projection(
                artifacts: list[c.JSON],
                ranges: dict[str, tuple[int, int]],
                hashes: c.Record,
                *,
                b2: bool = False,
                b2u: bool = False,
                retained_failure: bool = False,
                project_metadata: Callable[..., list[c.JSON]] = original_projection,
            ) -> list[c.JSON]:
                nonlocal injected
                if (
                    mode == "overlap"
                    and (b2u if configured_removal else b2)
                    and last in ranges
                ):
                    injected = True
                    ranges[last] = (ranges[previous_checkpoint][0], ranges[last][1])
                return project_metadata(
                    artifacts,
                    ranges,
                    hashes,
                    b2=b2,
                    b2u=b2u,
                    retained_failure=retained_failure,
                )

            with (
                patch.object(Scanner, "artifact", artifact),
                patch.object(c.BudgetLedger, "save", save),
                patch.object(runner, "c5_artifact_metadata", projection),
            ):
                actual = self.exercise_finalization(
                    model,
                    invalid_mode=mode,
                    expected_physical=expected_physical,
                )
            self.assertTrue(injected)
            failure = actual["failure"]
            primary, finalization, phase = expected_codes[mode]
            expected_primary: str | None = primary
            if configured_removal:
                expected_primary = None
                finalization = (
                    "b2u_final_evidence_incomplete"
                    if mode in ("missing", "settlement")
                    else finalization
                )
            self.assertEqual(failure["primary_safe_code"], expected_primary)
            self.assertEqual(failure["finalization_safe_code"], finalization)
            expected_failures: list[c.JSON] = [
                {
                    "phase": phase,
                    "safe_code": expected_codes[mode][1]
                    if configured_removal and mode in ("missing", "settlement")
                    else finalization,
                },
            ]
            if configured_removal:
                expected_failures.insert(
                    0,
                    {
                        "phase": "b2u_final_evidence_incomplete",
                        "safe_code": finalization,
                    },
                )
            if mode == "deadline":
                if configured_removal:
                    expected_failures.append(
                        {
                            "phase": "b2_failure_inventory_incomplete",
                            "safe_code": "b2_final_inventory_deadline",
                        }
                    )
                expected_failures.extend(
                    [
                        {
                            "phase": "b2_failure_records_incomplete",
                            "safe_code": "c5_failure_finalization_deadline",
                        },
                        {
                            "phase": "b2_failure_finalization_deadline",
                            "safe_code": "b2_failure_finalization_deadline",
                        },
                    ]
                )
                late = c.mapping(
                    c.strict_json((target / "failure-finalization.json").read_bytes())
                )
                self.assertEqual(
                    late["finalization_failures"],
                    expected_failures
                    + [
                        {
                            "phase": "b2_failure_final_evidence_incomplete",
                            "safe_code": "b2_final_inventory_deadline"
                            if configured_removal
                            else "b2_failure_finalization_deadline",
                        },
                    ],
                )
            self.assertEqual(failure["finalization_failures"], expected_failures)
            self.assertEqual(actual["terminal"]["primary_safe_code"], expected_primary)
            self.assertEqual(actual["terminal"]["finalization_safe_code"], finalization)
            self.assertEqual(
                {path: c.sha256((target / path).read_bytes()) for path in originals},
                originals,
            )
            if mode == "missing":
                self.assertFalse(
                    (target / "checkpoints" / last / "manifest.json").exists()
                )
            if mode == "settlement":
                previous_terminal = (
                    c.validate_b2u_terminal if suite.b2u else c.validate_b2_terminal
                )(c.strict_json((target / "terminal-before-failure.json").read_bytes()))
                self.assertEqual(
                    previous_terminal["result"], "proof_complete_hazards_excluded"
                )
                self.assertIsNone(previous_terminal["primary_safe_code"])
                self.assertIsNone(previous_terminal["finalization_safe_code"])
                self.assertTrue(
                    (target / "final-evidence-before-failure.json").is_file()
                )
                self.assertEqual(actual["external"]["completion_kind"], "none")

    def test_late_decode_preserves_observed_channel_and_occurrence_prefix(self) -> None:
        # Begin the decode extension with its already accepted bounded fixture.
        self.exercise_decode(scale=False)

    def test_full_scale_late_decode_retains_the_same_observed_prefix_and_quarantine(
        self,
    ) -> None:
        self.exercise_decode(scale=True)

    def exercise_decode(self, *, scale: bool) -> None:
        import contract as c

        # G17AD 8.1 preserves observed matches and their original hashes after
        # decode failure. An incomplete observation cannot become a clear row.
        for model in B2PhysicalSettlementTests().physical_model():
            self.prepare_originals(
                model, hazards=True, finalization_failure=True, scale=scale
            )
            expected_physical = (
                sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
            )
            actual = self.exercise_finalization(
                model,
                decode_failure=True,
                expected_physical=expected_physical,
            )
            failure = actual["failure"]
            self.assertEqual(failure["known_leak_channels"], ["B2H_G"])
            manifests = c.sequence(failure["retained_scan_findings"])
            self.assertEqual(len(manifests), 1)
            retained = c.validate_b2_finding_manifest(manifests[0])
            self.assertEqual(retained["checkpoint_id"], "B2H_E_05")
            self.assertEqual(retained["source_hashes"], model["sources"])
            self.assertEqual(
                retained["originals_manifest_sha256"], model["manifests"]["B2H_E_05"]
            )
            self.assertIs(retained["complete"], False)
            findings = c.sequence(retained["findings"])
            self.assertEqual(len(findings), 1)
            finding = c.validate_b2_finding(findings[0])
            self.assertEqual(finding["channel"], "G")
            self.assertEqual(
                finding["artifact_ref"],
                "checkpoints/B2H_E_05/outputs/work/terraform.tfstate",
            )
            self.assertEqual(finding["artifact_sha256"], c.sha256(actual["decode_raw"]))
            self.assertEqual(finding["location"], "|ascii:10|occurrence:0")
            self.assertEqual(finding["origin"], "unexpected")
            self.assertIsNone(finding["origin_ref"])
            self.assertIs(finding["expected"], False)
            self.assertEqual(finding["disposition"], "forbidden_secret")

    def test_full_scale_final_negative_owners_preserve_all_matches_and_completed_execution(
        self,
    ) -> None:
        import contract as c

        # Preserve every original under the complete physical scale contract.
        for model in B2PhysicalSettlementTests().physical_model():
            self.prepare_originals(model, hazards=True, finalization_failure=True)
            originals = {
                path.relative_to(model["evidence"]): c.sha256(path.read_bytes())
                for path in (model["evidence"] / "checkpoints").rglob("*")
                if path.is_file()
            }
            for case, source_case, channel in (
                ("B2M", "B2M", "G"),
                ("B2P", "B2S", "HS"),
                ("B2C", "B2C", "G"),
            ):
                path = model["evidence"] / case / "outputs/work/scale-0000.txt"
                path.write_bytes(
                    model["channels_by_case"][source_case][channel].encode()
                )
            for case, channel in (("B2S", "HS"), ("B2H", "HE")):
                path = model["evidence"] / case / "outputs/work/terraform.tfstate"
                document = c.mapping(c.strict_json(path.read_bytes()))
                resource = c.mapping(c.sequence(document["resources"])[0])
                instance = c.mapping(c.sequence(resource["instances"])[0])
                c.mapping(instance["attributes"])["name"] = model["channels_by_case"][
                    case
                ][channel]
                path.write_bytes(c.encode(document))
            actual = self.exercise_finalization(
                model,
                unexpected=True,
                expected_primary="canonical_lifecycle_forbidden_persistence",
            )
            results = [
                c.mapping(item) for item in c.sequence(actual["summary"]["b2_results"])
            ]
            self.assertTrue(
                all(item["proof_result"] == "valid_fail" for item in results)
            )
            self.assertTrue(
                all(
                    c.mapping(stage)["actual_exits"]
                    == c.mapping(stage)["expected_exits"]
                    for item in results
                    for stage in c.sequence(item["stages"])
                )
            )
            self.assertEqual(
                sum(
                    c.integer(c.mapping(item["observed_counts"])["received"])
                    for item in results
                ),
                22,
            )
            self.assertEqual(
                sum(
                    c.integer(c.mapping(item["observed_counts"])["effects"])
                    for item in results
                ),
                5,
            )
            self.assertEqual(
                sum(
                    c.mapping(row)["check"] == "match"
                    for row in c.sequence(actual["summary"]["artifact_metadata"])
                ),
                26,
            )
            failure = c.mapping(
                c.strict_json((actual["root"] / "failure.json").read_bytes())
            )
            self.assertEqual(
                {c.string(item) for item in c.sequence(failure["known_leak_channels"])},
                {
                    "B2M_G",
                    "B2S_HS",
                    "B2C_G",
                    "B2H_HE",
                },
            )
            manifests = [
                c.validate_b2_finding_manifest(item)
                for item in c.sequence(failure["retained_scan_findings"])
            ]
            self.assertEqual(
                [item["checkpoint_id"] for item in manifests],
                ["B2M_R_05", "B2P_E_05", "B2S_R_05", "B2C_R_05", "B2H_E_05"],
            )
            self.assertEqual(
                [len(c.sequence(item["findings"])) for item in manifests],
                [2, 2, 2, 2, 2],
            )
            for manifest in manifests:
                case = c.string(manifest["case_id"])
                self.assertIs(manifest["complete"], True)
                self.assertEqual(manifest["source_hashes"], model["sources"])
                self.assertEqual(
                    manifest["originals_manifest_sha256"],
                    c.sha256(
                        (
                            actual["root"]
                            / c.string(manifest["originals_manifest_ref"])
                        ).read_bytes()
                    ),
                )
                expected_ref = (
                    case
                    + "/outputs/work/"
                    + (
                        "terraform.tfstate"
                        if case in ("B2S", "B2H")
                        else "scale-0000.txt"
                    )
                )
                expected_channel = {
                    "B2M": "G",
                    "B2P": "B2S_HS",
                    "B2S": "HS",
                    "B2C": "G",
                    "B2H": "HE",
                }[case]
                findings = [
                    c.mapping(item) for item in c.sequence(manifest["findings"])
                ]
                self.assertEqual(
                    {item["location_kind"] for item in findings},
                    {"byte_offset", "json_pointer"}
                    if case in ("B2S", "B2H")
                    else {"byte_offset", "decoded_value"},
                )
                for finding in findings:
                    self.assertEqual(finding["artifact_ref"], expected_ref)
                    self.assertEqual(
                        finding["artifact_sha256"],
                        c.sha256((actual["root"] / expected_ref).read_bytes()),
                    )
                    self.assertEqual(finding["channel"], expected_channel)
                    self.assertEqual(finding["origin"], "unexpected")
                    self.assertIsNone(finding["origin_ref"])
                    self.assertIs(finding["expected"], False)
            self.assertEqual(
                {
                    relative: c.sha256((actual["root"] / relative).read_bytes())
                    for relative in originals
                },
                originals,
            )

    def test_full_scale_clear_control_and_actual_hazards_use_real_finalization(
        self,
    ) -> None:
        # Exercise the two independent full-scale 12,000-file acceptance models.
        import contract as c

        for hazards in (False, True):
            with self.subTest(hazards=hazards):
                for model in B2PhysicalSettlementTests().physical_model():
                    self.prepare_originals(model, hazards=hazards)
                    actual = self.exercise_finalization(model)
                    rows = c.sequence(actual["summary"]["artifact_metadata"])
                    # The immutable compatibility Q3 control is a physical match
                    # in both models; only the twenty B2 copies are conditional.
                    self.assertEqual(
                        sum(c.mapping(row)["check"] == "match" for row in rows),
                        21 if hazards else 1,
                    )
                    self.assertEqual(
                        sum(
                            c.mapping(row)["logical_class"]
                            == "declared_unsafe_tmp_control"
                            and c.mapping(row)["check"] == "match"
                            for row in rows
                        ),
                        1,
                    )
                    findings = [
                        c.mapping(finding)
                        for path in actual["root"].glob("checkpoints/B2*/findings.json")
                        for finding in c.sequence(
                            c.mapping(c.strict_json(path.read_bytes()))["findings"]
                        )
                    ]
                    self.assertEqual(
                        {finding["channel"] for finding in findings},
                        {"HS", "HE"} if hazards else set(),
                    )
                    self.assertTrue(
                        all(finding["expected"] is True for finding in findings)
                    )
                    terminal = c.validate_b2_terminal(
                        c.strict_json((actual["root"] / "terminal.json").read_bytes())
                    )
                    self.assertEqual(
                        terminal["result"], "proof_complete_hazards_excluded"
                    )

    def test_full_scale_unexpected_persistence_preserves_valid_failure_first(
        self,
    ) -> None:
        import contract as c

        for model in B2PhysicalSettlementTests().physical_model():
            self.prepare_originals(model, hazards=True, unexpected=True)
            actual = self.exercise_finalization(model, unexpected=True)
            rows = c.sequence(actual["summary"]["artifact_metadata"])
            self.assertEqual(
                sum(c.mapping(row)["check"] == "match" for row in rows), 22
            )
            findings = [
                c.mapping(item)
                for path in actual["root"].glob("checkpoints/B2*/findings.json")
                for item in c.sequence(
                    c.mapping(c.strict_json(path.read_bytes()))["findings"]
                )
            ]
            forbidden = [item for item in findings if item["expected"] is False]
            self.assertEqual(len(forbidden), 2)
            self.assertEqual({item["channel"] for item in forbidden}, {"G"})
            self.assertEqual(
                {item["disposition"] for item in forbidden}, {"forbidden_secret"}
            )
            self.assertEqual(len({item["location"] for item in forbidden}), 2)
            self.assertEqual({item["channel"] for item in findings}, {"HS", "HE", "G"})

    def test_terminal_write_and_fsync_failure_preserve_both_causes_and_previous_terminal(
        self,
    ) -> None:
        import contract as c

        # G17AD failure settlement requires Invalid on incomplete evidence,
        # an independent finalization cause, retained originals and no credit.
        for fault in ("write_after", "fsync"):
            with self.subTest(fault=fault):
                for model in B2PhysicalSettlementTests().physical_model():
                    self.prepare_originals(
                        model, hazards=True, unexpected=True, terminal_failure=True
                    )
                    actual = self.exercise_finalization(
                        model, unexpected=True, terminal_failure=fault
                    )
                    self.assertEqual(
                        sum(
                            c.mapping(row)["check"] == "match"
                            for row in c.sequence(
                                actual["summary"]["artifact_metadata"]
                            )
                        ),
                        22,
                    )
                    self.assertLessEqual(actual["sizes"]["nonartifact_nodes"], 20000)
                    self.assertLessEqual(actual["sizes"]["combined_nodes"], 88000)

    def test_late_scan_failure_retains_1200_independent_snapshot_rows_and_quarantines(
        self,
    ) -> None:
        # Retain every matching or incomplete physical snapshot under G17AD.
        import contract as c

        for model in B2PhysicalSettlementTests().physical_model():
            self.prepare_originals(model, hazards=True, finalization_failure=True)
            actual = self.exercise_finalization(model, scan_failure_after=8306)
            rows = actual["retained_snapshots"]
            self.assertEqual(len(rows), 1200)
            self.assertLess(len({row["sha256"] for row in rows}), len(rows))
            self.assertTrue(
                all(
                    row["check"] == "match" or row["completeness"] == "incomplete"
                    for row in rows
                )
            )
            self.assertLessEqual(
                len(c.sequence(actual["summary"]["artifact_metadata"])), 4000
            )
            self.assertLessEqual(actual["sizes"]["nonartifact_nodes"], 20000)
            self.assertLessEqual(actual["sizes"]["combined_nodes"], 88000)
            self.assertEqual(
                sum(
                    c.mapping(artifact)["format"] != "directory"
                    for record in model["records"].values()
                    for artifact in c.sequence(record["artifacts"])
                ),
                9500,
            )


class B2BudgetTests(unittest.TestCase):
    """Exercise durable B2 accounting with offline children and no native grant."""

    def test_first_native_grant_cannot_supply_repair_credit(self) -> None:
        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            path, _ = self.fixture(Path(folder))
            current = path.read_bytes()
            for grant in (
                "client-key-material-b2-first-native-v1",
                "client-key-material-b2-repair-1-native-v1",
                "client-key-material-b2-repair-2-native-v1",
                "client-key-material-b2-repair-3-native-v1",
                "client-key-material-b2-repair-4-native-v1",
                "client-key-material-b2-repair-5-native-v1",
                "client-key-material-b2-repair-6-native-v1",
                "client-key-material-b2-repair-7-native-v1",
            ):
                prior = c.mapping(c.strict_json(current))
                prior["grant"] = grant
                path.write_bytes(c.encode(prior))
                with self.assertRaisesRegex(c.Invalid, "budget_grant_identity"):
                    c.BudgetLedger(path, c.B2_SUITE_CONTRACT)
                self.assertEqual(path.read_bytes(), c.encode(prior))
            path.write_bytes(current)
            ledger = c.BudgetLedger(path, c.B2_SUITE_CONTRACT)
            try:
                self.assertIsNone(ledger.current)
                self.assertEqual(ledger.value["runs"], [])
            finally:
                ledger.close()

    def test_parent_fault_pipe_preserves_first_safe_code_through_quarantine(
        self,
    ) -> None:
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch

        import contract as c
        import isolation
        import run_proof as runner

        wire = c.encode({"fault": "unowned_trace_event"}) + c.encode(
            {"fault": "unit_later_failure"}
        )

        class FaultNamespace:
            def __init__(
                self,
                _bundle: Path,
                _source: Path,
                evidence: Path,
                *,
                configuration: c.Record,
            ) -> None:
                self.evidence = evidence
                self.configuration = configuration
                self.namespace_pid = 1
                self.status_fd = -1
                self.process = MagicMock()
                self.process.poll.return_value = 0

            def start(self) -> None:
                self.event_fd, event_write = os.pipe()
                self.fault_fd, fault_write = os.pipe()
                os.close(event_write)
                try:
                    self_written = os.write(fault_write, wire)
                    assert self_written == len(wire)
                finally:
                    os.close(fault_write)
                for name in ("outer.stdout", "outer.stderr"):
                    isolation.write_private(self.evidence / name, b"")

            def census(self) -> None:
                pass

            def terminate(self) -> c.Record:
                return {
                    "all_owned_dead": True,
                    "reap_complete": True,
                    "namespace_identified": True,
                    "bwrap_exit": 2,
                    "descendant_exits": [],
                }

            def close_pipes(self) -> None:
                os.close(self.event_fd)
                os.close(self.fault_fd)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.fixture(root)
            evidence = root / "evidence"
            suite = c.B2_SUITE_CONTRACT
            qualified = c.sha256((bundle / "bundle.json").read_bytes())
            sources: c.Record = {name: "0" * 64 for name in c.B2_SOURCES}
            with (
                patch.object(c, "check_environment"),
                patch.object(c, "validate_bundle", return_value=({}, qualified)),
                patch.object(c, "source_inventory", return_value=sources),
                patch.object(
                    c,
                    "parse_cli",
                    side_effect=[
                        (suite, bundle, evidence),
                        c.Invalid("unit_guard"),
                        c.Invalid("unit_guard"),
                    ],
                ),
                patch.object(c, "ledger_path", return_value=path),
                patch.object(c, "QUALIFIED_BUNDLE_HASH", qualified),
                patch.object(isolation, "OwnedNamespace", FaultNamespace),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(runner.main(), 2)
            failure = c.mapping(c.strict_json((evidence / "failure.json").read_bytes()))
            terminal = c.validate_b2_terminal(
                c.strict_json((evidence / "terminal.json").read_bytes())
            )
            ledger = c.mapping(c.strict_json(path.read_bytes()))
            run = c.mapping(c.sequence(ledger["runs"])[0])
            completion = c.validate_b2_external_completion(run["completion"])
            for record in (failure, terminal, completion):
                self.assertEqual(record["primary_safe_code"], "unowned_trace_event")
            self.assertEqual(
                (evidence / "Q0-peer/outer-faults.jsonl").read_bytes(), wire
            )
            self.assertIs(ledger["blocked"], True)
            self.assertEqual(run["status"], "quarantined")
            self.assertEqual(run["reserved"], suite.limits)
            self.assertEqual(run["checkpoint_admissions"], [])
            self.assertEqual(failure["command_admissions"], [])
            with self.assertRaises(c.Invalid):
                c.BudgetLedger(path, suite)

    def fixture(self, root: Path) -> tuple[Path, Path]:
        import contract as c

        path, bundle = LifecycleContractTests().ledger_fixture(root)
        path.write_bytes(c.encode(c.empty_budget(c.B2_SUITE_CONTRACT)))
        return path, bundle

    def test_valid_startup_fixture_reaches_owned_boundary_and_closes(self) -> None:
        self.exercise_startup_custody("none")

    def test_custody_write_failures_quarantine_reserved_grant_and_close_before_launch(
        self,
    ) -> None:
        for mode in ("write_before", "write_after"):
            with self.subTest(mode=mode):
                self.exercise_startup_custody(mode)

    def exercise_startup_custody(self, mode: str) -> None:
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch

        import contract as c
        import isolation
        import run_proof as runner

        # G17AD 8.1/9-A09: a reserved grant remains non-reusable on write
        # failure, with retained evidence, a quarantined ledger and released lock.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.fixture(root)
            evidence = root / "evidence"
            suite = c.B2_SUITE_CONTRACT
            qualified = c.sha256((bundle / "bundle.json").read_bytes())
            sources: c.Record = {name: "0" * 64 for name in c.B2_SOURCES}
            real_ledger = c.BudgetLedger
            original_close = real_ledger.close
            original_write = isolation.write_private
            instances: list[c.BudgetLedger] = []
            closed: list[c.BudgetLedger] = []
            injected = False
            custody_raw: bytes | None = None

            def construct(
                selected_path: Path, selected_suite: c.SuiteContract
            ) -> c.BudgetLedger:
                ledger = real_ledger(selected_path, selected_suite)
                instances.append(ledger)
                return ledger

            def close(ledger: c.BudgetLedger) -> None:
                closed.append(ledger)
                original_close(ledger)

            def write(
                selected_path: Path, value: bytes, *, producer: str = "worker"
            ) -> None:
                nonlocal injected, custody_raw
                if selected_path == evidence / "custody.json":
                    custody_raw = value
                    if mode != "none" and not injected:
                        injected = True
                        if mode == "write_after":
                            original_write(selected_path, value, producer=producer)
                        raise OSError("unit_custody_write")
                original_write(selected_path, value, producer=producer)

            try:
                with (
                    patch.object(c, "check_environment"),
                    patch.object(c, "validate_bundle", return_value=({}, qualified)),
                    patch.object(c, "source_inventory", return_value=sources),
                    patch.object(
                        c,
                        "parse_cli",
                        side_effect=[
                            (suite, bundle, evidence),
                            c.Invalid("unit_guard"),
                            c.Invalid("unit_guard"),
                        ],
                    ),
                    patch.object(c, "ledger_path", return_value=path),
                    patch.object(c, "QUALIFIED_BUNDLE_HASH", qualified),
                    patch.object(real_ledger, "close", close),
                    patch.object(c, "BudgetLedger", construct),
                    patch.object(isolation, "write_private", write),
                    patch.object(
                        isolation,
                        "OwnedNamespace",
                        side_effect=c.Invalid("unit_before_namespace"),
                    ) as native,
                    redirect_stdout(io.StringIO()),
                ):
                    try:
                        status = runner.main()
                    finally:
                        if mode == "none":
                            native.assert_called_once()
                        else:
                            native.assert_not_called()
            finally:
                # Unit cleanup cannot masquerade as the main runner closing.
                if instances and not closed:
                    original_close(instances[0])
            self.assertEqual(status, 2)
            self.assertEqual(len(instances), 1)
            self.assertEqual(closed, instances)
            self.assertIs(injected, mode != "none")
            self.assertIsNotNone(custody_raw)
            if mode == "write_before":
                self.assertFalse((evidence / "custody.json").exists())
            else:
                self.assertEqual((evidence / "custody.json").read_bytes(), custody_raw)
            payload = c.mapping(c.strict_json(path.read_bytes()))
            row = c.mapping(c.sequence(payload["runs"])[0])
            self.assertIs(payload["blocked"], True)
            self.assertEqual(row["status"], "quarantined")
            self.assertEqual(row["reserved"], suite.limits)
            self.assertEqual(row["observed"], {field: 0 for field in c.BUDGET_FIELDS})
            self.assertEqual(row["checkpoint_admissions"], [])
            terminal = c.validate_b2_terminal(
                c.strict_json((evidence / "terminal.json").read_bytes())
            )
            self.assertEqual(terminal["result"], "invalid")
            self.assertEqual(terminal["settlement"], "quarantined")
            self.assertEqual(terminal["source_hashes"], sources)
            failure = c.mapping(c.strict_json((evidence / "failure.json").read_bytes()))
            self.assertEqual(failure["command_admissions"], [])
            self.assertEqual(failure["owned_lifetimes"], [])
            self.assertEqual(
                failure["primary_safe_code"],
                "unit_before_namespace"
                if mode == "none"
                else "required_evidence_invalid",
            )
            if mode != "none":
                self.assertEqual(
                    failure["finalization_safe_code"], "b2_custody_evidence_incomplete"
                )
                self.assertIn(
                    {
                        "phase": "b2_custody_evidence_incomplete",
                        "safe_code": "b2_custody_evidence_incomplete",
                    },
                    c.sequence(failure["finalization_failures"]),
                )
            with self.assertRaises(c.Invalid):
                real_ledger(path, suite)

    def test_closed_root_source_binding_lock_and_no_reusable_grant(self) -> None:
        from unittest.mock import patch

        import contract as c

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.fixture(root)
            suite = c.B2_SUITE_CONTRACT
            self.assertEqual(
                set(c.mapping(c.strict_json(path.read_bytes()))),
                {
                    "schema",
                    "grant",
                    "baseline",
                    "capacity",
                    "blocked",
                    "runs",
                    "counts",
                },
            )
            for legacy in (
                c.LEGACY_CONTRACT,
                c.LIFECYCLE_SUITE_CONTRACT,
                c.C5_SUITE_CONTRACT,
            ):
                with self.subTest(profile=legacy.profile), self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, legacy)
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, suite)
                with self.assertRaises(BlockingIOError):
                    c.BudgetLedger(path, suite)
                with self.assertRaises(c.Invalid):
                    ledger.reserve(
                        "unit-b2",
                        root / "run",
                        {name: "0" * 64 for name in c.C5_SOURCES},
                        bundle,
                    )
                self.assertIsNone(ledger.current)
                self.assertEqual(
                    c.mapping(c.strict_json(path.read_bytes()))["runs"], []
                )
                ledger.reserve(
                    "unit-b2",
                    root / "run",
                    {name: "0" * 64 for name in c.B2_SOURCES},
                    bundle,
                )
                assert ledger.current is not None
                self.assertEqual(len(ledger.current), 22)
                self.assertIsNone(ledger.current["completion"])
                self.assertEqual(ledger.current["completion_kind"], "none")
                self.assertEqual(ledger.current["reserved"], suite.limits)
                self.assertEqual(
                    ledger.current["unknown_totals"], list(c.BUDGET_FIELDS)
                )
                with self.assertRaisesRegex(c.Invalid, "b2_requires_complete_b2"):
                    ledger.complete(dict(ledger.counts))
                with self.assertRaises(c.Invalid):
                    ledger.admit_command("B2M", "B2M_B_01")
                for case in ("C5M", "C5N", "C5E"):
                    with self.subTest(case=case), self.assertRaises(c.Invalid):
                        ledger.admit_command(case, case + "_B_version")
                ledger.quarantine()
                payload = c.validate_b2_external_completion(
                    ledger.current["completion"]
                )
                self.assertIsNone(payload["observed"])
                self.assertEqual(payload["reserved"], suite.limits)
                self.assertEqual(payload["status"], "quarantined")
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, suite)

    def test_all_176_seals_and_both_conditional_admission_graphs(self) -> None:
        from unittest.mock import patch

        import contract as c
        from isolation import Journal

        for q2_length in (8, 10):
            with (
                self.subTest(q2_length=q2_length),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder)
                path, bundle = self.fixture(root)
                suite = c.B2_SUITE_CONTRACT
                with patch.object(
                    c,
                    "QUALIFIED_BUNDLE_HASH",
                    c.sha256((bundle / "bundle.json").read_bytes()),
                ):
                    ledger = c.BudgetLedger(path, suite)
                    ledger.reserve(
                        "unit-b2",
                        root / "run",
                        {name: "0" * 64 for name in c.B2_SOURCES},
                        bundle,
                    )
                    assert ledger.current is not None
                    zeros: c.Record = {key: 0 for key in c.BUDGET_FIELDS}
                    for case, names in (
                        ("Q0", ("probe",)),
                        ("Q1", c.COMMAND_IDS),
                        ("Q2", c.COMMAND_IDS[:q2_length]),
                    ):
                        journal = Journal(
                            root / (case + ".jsonl"),
                            "unit-b2",
                            case,
                            "supervisor",
                            "family",
                            None,
                            None,
                            suite=suite,
                        )
                        for name in names:
                            checkpoint = case + "_" + name
                            ledger.admit_command(case, checkpoint)
                            journal.ready(name, checkpoint)
                            event = journal.event("ipc_open", connection=checkpoint)
                            self.assertTrue(ledger.observe(event))
                            self.assertFalse(ledger.observe(event))
                            ledger.complete_command(
                                checkpoint,
                                {
                                    "command_id": name,
                                    "exit": 0,
                                    "signal": None,
                                    "not_started": False,
                                },
                            )
                        journal.seal()
                    journals: dict[str, Journal] = {}
                    # Only budget/order doubles: these hashes are not native evidence
                    # and the test deliberately never invokes successful settlement.
                    for checkpoint in suite.checkpoint_ids:
                        if checkpoint in (
                            "LC0",
                            "C5C0",
                            *(case + "0" for case in c.B2_CASES),
                        ):
                            ledger.seal_checkpoint(
                                checkpoint, "1" * 64, zeros, "2" * 64
                            )
                            continue
                        command: c.B2Command | c.C5Command | c.LifecycleCommand
                        if checkpoint.startswith("LC"):
                            case, command = "LC", c.lifecycle_command(checkpoint)
                        elif checkpoint.startswith("C5C"):
                            case, command = "C5C", c.c5_command(checkpoint)
                        else:
                            command = c.b2_command(checkpoint)
                            case = command.case_id
                        selected_journal = journals.get(case)
                        if selected_journal is None:
                            selected_journal = Journal(
                                root / (case + ".jsonl"),
                                "unit-b2",
                                case,
                                "supervisor",
                                "family",
                                None,
                                None,
                                suite=suite,
                            )
                            journals[case] = selected_journal
                        ledger.admit_command(case, checkpoint)
                        with self.assertRaises(c.Invalid):
                            ledger.admit_command(case, checkpoint)
                        selected_journal.ready(command.command, checkpoint)
                        ledger.observe(
                            selected_journal.event("ipc_open", connection=checkpoint)
                        )
                        outcome: c.Record = {
                            "command_id": checkpoint,
                            "exit": command.expected_exit,
                            "signal": None,
                            "not_started": False,
                        }
                        if case in c.B2_CASES:
                            with self.assertRaisesRegex(
                                c.Invalid, "b2_actual_exit_required"
                            ):
                                ledger.seal_checkpoint(
                                    checkpoint, "1" * 64, zeros, "2" * 64
                                )
                        ledger.seal_checkpoint(
                            checkpoint,
                            "1" * 64,
                            zeros,
                            "2" * 64,
                            actual_exit=None if case == "LC" else outcome,
                        )
                    for journal in journals.values():
                        journal.seal()
                    admissions = c.sequence(ledger.current["checkpoint_admissions"])
                    self.assertEqual(len(admissions), 180 + q2_length)
                    self.assertTrue(
                        all(
                            c.mapping(row)["status"] == "complete" for row in admissions
                        )
                    )
                    self.assertEqual(
                        list(c.mapping(ledger.current["checkpoint_manifests"])),
                        list(suite.checkpoint_ids),
                    )
                    groups = c.mapping(ledger.current["group_observed"])
                    expected = {
                        "B2": 110,
                        "compatibility": 70 + q2_length,
                        "Q": 11 + q2_length,
                        "LC": 34,
                        "C5C": 25,
                    }
                    for group, count in expected.items():
                        self.assertEqual(
                            c.mapping(groups[group])["plugin_connections"], count
                        )
                    for case in c.B2_CASES:
                        self.assertEqual(
                            c.mapping(groups[case])["plugin_connections"],
                            25 if case in ("B2P", "B2H") else 20,
                        )
                        for stage in c.B2_STAGES[case]:
                            self.assertEqual(
                                c.mapping(groups[case + "_" + stage])[
                                    "plugin_connections"
                                ],
                                10 if stage == "B" else 5,
                            )
                    self.assertEqual(
                        ledger.counts["plugin_connections"], 180 + q2_length
                    )
                    ledger.quarantine(counts_complete=True)
                    completion = c.validate_b2_external_completion(
                        ledger.current["completion"]
                    )
                    self.assertEqual(completion["observed"], ledger.counts)
                    self.assertEqual(completion["completion_kind"], "none")
                    self.assertEqual(ledger.current["reserved"], suite.limits)
                    ledger.close()

    def test_command_overflow_is_charged_once_before_quarantine(self) -> None:
        from unittest.mock import patch

        import contract as c
        from isolation import Journal

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.fixture(root)
            suite = c.B2_SUITE_CONTRACT
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, suite)
                ledger.reserve(
                    "unit-b2",
                    root / "run",
                    {name: "0" * 64 for name in c.B2_SOURCES},
                    bundle,
                )
                assert ledger.current is not None
                checkpoint = "B2M_B_01"
                ledger.current["checkpoint_manifests"] = {
                    name: "1" * 64
                    for name in suite.checkpoint_ids[
                        : suite.checkpoint_ids.index(checkpoint)
                    ]
                }
                ledger.admit_command("B2M", checkpoint)
                journal = Journal(
                    root / "events.jsonl",
                    "unit-b2",
                    "B2M",
                    "supervisor",
                    "family",
                    None,
                    None,
                    suite=suite,
                )
                journal.ready("version", checkpoint)
                for number in range(4):
                    event = journal.event(
                        "ipc_open", connection="connection-" + str(number)
                    )
                    self.assertTrue(ledger.observe(event))
                    self.assertFalse(ledger.observe(event))
                with self.assertRaisesRegex(c.Invalid, "b2_command_budget_exceeded"):
                    ledger.observe(journal.event("ipc_open", connection="overflow"))
                row = c.mapping(
                    c.sequence(c.mapping(c.strict_json(path.read_bytes()))["runs"])[0]
                )
                self.assertEqual(c.mapping(row["observed"])["plugin_connections"], 5)
                for group in ("B2", "B2M", "B2M_B"):
                    self.assertEqual(
                        c.mapping(c.mapping(row["group_observed"])[group])[
                            "plugin_connections"
                        ],
                        5,
                    )
                ledger.quarantine(counts_complete=True)
                self.assertEqual(ledger.current["reserved"], suite.limits)
                journal.seal()
                ledger.close()
                with self.assertRaises(c.Invalid):
                    c.BudgetLedger(path, suite)

    def test_each_durable_boundary_failure_prevents_reentry(self) -> None:
        from unittest.mock import patch

        import contract as c

        for phase in ("reserve", "admit", "seal", "quarantine"):
            for target in ("fsync", "replace", "sync_directory"):
                with (
                    self.subTest(phase=phase, target=target),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    path, bundle = self.fixture(root)
                    suite = c.B2_SUITE_CONTRACT
                    with patch.object(
                        c,
                        "QUALIFIED_BUNDLE_HASH",
                        c.sha256((bundle / "bundle.json").read_bytes()),
                    ):
                        ledger = c.BudgetLedger(path, suite)
                        if phase != "reserve":
                            ledger.reserve(
                                "unit-b2",
                                root / "run",
                                {name: "0" * 64 for name in c.B2_SOURCES},
                                bundle,
                            )
                        assert phase == "reserve" or ledger.current is not None
                        if phase in ("admit", "seal"):
                            assert ledger.current is not None
                            ledger.current["checkpoint_manifests"] = {
                                name: "1" * 64
                                for name in suite.checkpoint_ids[
                                    : suite.checkpoint_ids.index("B2M_B_01")
                                ]
                            }
                            ledger.save()
                        if phase == "seal":
                            ledger.admit_command("B2M", "B2M_B_01")
                        owner = c if target == "sync_directory" else os
                        with (
                            patch.object(
                                owner, target, side_effect=OSError("unit_b2_durability")
                            ),
                            self.assertRaises(OSError),
                        ):
                            if phase == "reserve":
                                ledger.reserve(
                                    "unit-b2",
                                    root / "run",
                                    {name: "0" * 64 for name in c.B2_SOURCES},
                                    bundle,
                                )
                            elif phase == "admit":
                                ledger.admit_command("B2M", "B2M_B_01")
                            elif phase == "seal":
                                ledger.seal_checkpoint(
                                    "B2M_B_01",
                                    "1" * 64,
                                    {key: 0 for key in c.BUDGET_FIELDS},
                                    "2" * 64,
                                    actual_exit=c.b2_expected_exit(
                                        c.b2_command("B2M_B_01")
                                    ),
                                )
                            else:
                                ledger.quarantine()
                        assert ledger.current is not None
                        self.assertEqual(ledger.current["reserved"], suite.limits)
                        self.assertIsNone(ledger.current["final_evidence"])
                        self.assertNotEqual(
                            ledger.current["status"], "verified_complete"
                        )
                        ledger.close()
                        with self.assertRaises(c.Invalid):
                            c.BudgetLedger(path, suite)


class B2RunTests(unittest.TestCase):
    def run_record(self) -> contract.Record:
        import contract as c

        value = cast(c.Record, C5ResultTests().run_record())
        suite = c.B2_SUITE_CONTRACT
        identity = c.sequence(value["isolation_check_results"])[0]
        endpoint = value["endpoint"]
        hashes: c.Record = {name: "1" * 64 for name in c.B2_SOURCES}
        del value["c5_checkpoint_ids"]
        del value["c5_checkpoint_manifests"]
        value.update(
            {
                "schema": suite.run_schema,
                "evidence_profile": suite.profile,
                "suite": suite.suite,
                "source_commit": suite.baseline,
                "source_file_hashes": hashes,
                "case_ids": list(suite.cases),
                "isolation_check_results": [identity for _ in suite.cases],
                "artifact_expectations": {case: [] for case in suite.cases},
                "budgets": c.suite_budgets(suite),
                "grant_binding": cast(
                    c.Record,
                    {
                        "grant": suite.grant,
                        "baseline": suite.baseline,
                        "contract_blob": suite.contract_blob,
                        "source_hashes": hashes,
                        "bundle_manifest_hash": c.QUALIFIED_BUNDLE_HASH,
                    },
                ),
                "compatibility_c5_checkpoint_ids": list(c.B2_COMPATIBILITY_CHECKPOINTS),
                "compatibility_c5_checkpoint_manifests": {
                    name: "2" * 64 for name in c.B2_COMPATIBILITY_CHECKPOINTS
                },
                "b2_checkpoint_ids": list(c.B2_CHECKPOINT_IDS),
                "b2_checkpoint_manifests": {
                    name: "2" * 64 for name in c.B2_CHECKPOINT_IDS
                },
                "case_endpoints": {case: endpoint for case in ("C5C", *c.B2_CASES)},
                "proof_completion": "complete",
                "operation_admissibility": "exclusions_required",
                "primary_safe_code": None,
                "finalization_safe_code": None,
            }
        )
        return value

    def test_complete_and_every_stopped_checkpoint_prefix_roundtrip(self) -> None:
        import contract as c

        suite = c.B2_SUITE_CONTRACT
        value = self.run_record()
        self.assertEqual(len(value), 25)
        self.assertEqual(c.validate_run(c.strict_json(c.encode(value)), suite), value)
        for old in (c.LEGACY_CONTRACT, c.LIFECYCLE_SUITE_CONTRACT, c.C5_SUITE_CONTRACT):
            with self.subTest(profile=old.profile), self.assertRaises(c.Invalid):
                c.validate_run(value, old)
        for length in range(len(suite.checkpoint_ids) + 1):
            with self.subTest(prefix=length):
                partial = self.run_record()
                selected = set(suite.checkpoint_ids[:length])
                for field in (
                    "checkpoint_manifests",
                    "compatibility_c5_checkpoint_manifests",
                    "b2_checkpoint_manifests",
                ):
                    partial[field] = {
                        key: digest
                        for key, digest in c.mapping(partial[field]).items()
                        if key in selected
                    }
                owners = {name[:3] for name in selected if not name.startswith("LC")}
                partial.update(
                    {
                        "completion_state": "stopped",
                        "proof_completion": "incomplete",
                        "operation_admissibility": "blocked",
                        "primary_safe_code": "unit_stopped_prefix",
                        "case_endpoints": {case: value["endpoint"] for case in owners},
                        "isolation_check_results": c.sequence(
                            value["isolation_check_results"]
                        )[: 10 + len(owners)],
                    }
                )
                self.assertEqual(
                    c.validate_run(c.strict_json(c.encode(partial)), suite), partial
                )

    def test_mixed_sources_missing_owners_and_wrong_completion_rejected(self) -> None:
        import contract as c

        changes: tuple[tuple[str, c.JSON], ...] = (
            ("source_file_hashes", {name: "1" * 64 for name in c.C5_SOURCES}),
            ("compatibility_c5_checkpoint_ids", list(c.C5_CHECKPOINT_IDS)),
            ("b2_checkpoint_ids", list(reversed(c.B2_CHECKPOINT_IDS))),
            ("b2_checkpoint_manifests", {}),
            ("compatibility_c5_checkpoint_manifests", {}),
            ("case_endpoints", {}),
            ("primary_safe_code", "unit_lost_evidence"),
            ("proof_completion", "incomplete"),
            ("operation_admissibility", "blocked"),
            ("source_commit", c.C5_BASELINE),
            ("budgets", c.suite_budgets(c.C5_SUITE_CONTRACT)),
            ("terminal_ref", "alternate.json"),
            ("c5_results", []),
        )
        for field, replacement in changes:
            with self.subTest(field=field), self.assertRaises(c.Invalid):
                c.validate_run(
                    {**self.run_record(), field: replacement}, c.B2_SUITE_CONTRACT
                )
        for defect in ("gap", "future_endpoint", "future_checkpoint"):
            value = self.run_record()
            value.update(
                {
                    "completion_state": "stopped",
                    "proof_completion": "incomplete",
                    "operation_admissibility": "blocked",
                }
            )
            if defect == "gap":
                del c.mapping(value["b2_checkpoint_manifests"])["B2M_B_01"]
            elif defect == "future_endpoint":
                value["b2_checkpoint_manifests"] = {}
            else:
                del c.mapping(value["case_endpoints"])["B2H"]
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_run(value, c.B2_SUITE_CONTRACT)

    def test_declared_budget_views_and_nontransferable_allocations(self) -> None:
        import contract as c

        budgets = c.suite_budgets(c.B2_SUITE_CONTRACT)
        for field in c.BUDGET_FIELDS:
            self.assertEqual(
                sum(
                    c.integer(c.mapping(budgets[group])[field])
                    for group in ("Q", "LC", "C5C")
                ),
                c.mapping(budgets["compatibility"])[field],
            )
            self.assertEqual(
                c.integer(c.mapping(budgets["compatibility"])[field])
                + c.integer(c.mapping(budgets["B2"])[field]),
                c.mapping(budgets["aggregate"])[field],
            )
        limits = c.mapping(budgets["limits"])
        self.assertEqual(
            [
                limits[key]
                for key in (
                    "command_seconds",
                    "b2_case_seconds",
                    "b2_group_seconds",
                    "suite_seconds",
                )
            ],
            [120, 300, 1200, 3000],
        )
        self.assertEqual(
            [
                limits[key]
                for key in (
                    "b2_case_bytes",
                    "b2_group_bytes",
                    "compatibility_bytes",
                    "outer_bytes",
                    "suite_bytes",
                )
            ],
            [134217728, 671088640, 805306368, 134217728, 1610612736],
        )
        self.assertEqual(limits["b2_snapshot_entries"], 128)
        self.assertEqual(limits["b2_snapshot_bytes"], 67108864)
        self.assertEqual(limits["b2_summary_artifact_rows"], 4000)
        self.assertEqual(limits["b2_nonartifact_nodes"], 20000)
        self.assertEqual(limits["b2_whole_record_nodes"], 88000)
        self.assertEqual(limits["decode_nodes"], 100000)


class B2SummaryTests(unittest.TestCase):
    def summary(self) -> contract.Record:
        import contract as c
        from run_proof import c5_case_result

        value = cast(c.Record, LifecycleSchemaTests().summary())
        suite = c.B2_SUITE_CONTRACT
        raw, checkpoints, admissions = C5RunnerTests().case_evidence("C5C")
        compatibility = c5_case_result(
            "C5C",
            cast(c.Record, raw),
            cast(dict[str, c.Record], checkpoints),
            cast(list[c.JSON], admissions),
            namespace_started=True,
            verified=True,
        )
        b2_results: list[c.JSON] = [B2ResultTests().case(case) for case in c.B2_CASES]
        value.update(
            {
                "schema": suite.summary_schema,
                "evidence_profile": suite.profile,
                "suite": suite.suite,
                "source_commit": suite.baseline,
                "compatibility_c5": compatibility,
                "b2_results": b2_results,
                "completion_state": "complete",
                "terminal_ref": "terminal.json",
                "proof_completion": "complete",
                "operation_admissibility": "exclusions_required",
                "primary_safe_code": None,
                "finalization_safe_code": None,
                "finding_manifest_refs": [
                    "checkpoints/" + row.checkpoint + "/findings.json"
                    for row in c.B2_COMMANDS
                ],
            }
        )
        counts = c.mapping(c.mapping(value["totals"])["request_counts"])
        for key in c.COUNTERS:
            if key not in c.CLIENT_COUNTERS:
                counts[key] = (
                    c.integer(counts[key])
                    + c.integer(c.mapping(compatibility["request_counts"])[key])
                    + sum(
                        c.integer(c.mapping(c.mapping(result)["observed_counts"])[key])
                        for result in b2_results
                    )
                )
        status = c.mapping(value["grant_status"])
        status["reserved"] = dict(suite.limits)
        status["conservative_consumption"] = dict(suite.limits)
        status["observed"] = {
            key: 190 if key == "plugin_connections" else counts[key]
            for key in c.BUDGET_FIELDS
        }
        return value

    def artifact(self) -> contract.Record:
        return {
            "logical_class": "ordinary_output",
            "expected": True,
            "exists": True,
            "bytes": 8,
            "sha256": "3" * 64,
            "format": "text",
            "check": "clear",
            "completeness": "complete",
        }

    def test_complete_summary_retains_both_forbidden_controls_and_once_only_totals(
        self,
    ) -> None:
        import contract as c

        value = self.summary()
        self.assertEqual(len(value), 21)
        self.assertEqual(
            c.validate_summary(c.strict_json(c.encode(value)), c.B2_SUITE_CONTRACT),
            value,
        )
        counts = c.mapping(c.mapping(value["totals"])["request_counts"])
        self.assertEqual((counts["received"], counts["effects"]), (62, 16))
        self.assertEqual(len(c.sequence(value["finding_manifest_refs"])), 110)
        for result in c.sequence(value["b2_results"]):
            row = c.mapping(result)
            hazard = row["case_id"] in c.B2_HAZARD_CASES
            self.assertEqual(row["omission"], "fail" if hazard else "pass")
            self.assertEqual(
                row["admissibility"], "forbidden" if hazard else "candidate_admissible"
            )
        for old in (c.LEGACY_CONTRACT, c.LIFECYCLE_SUITE_CONTRACT, c.C5_SUITE_CONTRACT):
            with self.subTest(profile=old.profile), self.assertRaises(c.Invalid):
                c.validate_summary(value, old)

    def test_wrong_controls_counts_references_and_completion_are_rejected(self) -> None:
        import contract as c

        changes: tuple[tuple[str, c.JSON], ...] = (
            ("b2_results", []),
            ("compatibility_c5", []),
            ("finding_manifest_refs", []),
            ("operation_admissibility", "candidate_admissible"),
            ("proof_completion", "incomplete"),
            ("primary_safe_code", "unit_failure"),
            ("finalization_safe_code", "unit_write_failure"),
            ("c5_results", []),
        )
        for field, replacement in changes:
            with self.subTest(field=field), self.assertRaises(c.Invalid):
                c.validate_summary(
                    {**self.summary(), field: replacement}, c.B2_SUITE_CONTRACT
                )
        for defect in (
            "hazard_pass",
            "count_twice",
            "reference_duplicate",
            "case_order",
        ):
            value = self.summary()
            results = c.sequence(value["b2_results"])
            if defect == "hazard_pass":
                c.mapping(results[2])["omission"] = "pass"
            elif defect == "count_twice":
                c.mapping(c.mapping(value["totals"])["request_counts"])["received"] = 84
            elif defect == "reference_duplicate":
                refs = c.sequence(value["finding_manifest_refs"])
                refs.append(refs[0])
            else:
                results.reverse()
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_summary(value, c.B2_SUITE_CONTRACT)

    def test_finalization_failure_keeps_each_missing_or_matching_metadata_row(
        self,
    ) -> None:
        import contract as c

        value = self.summary()
        value.update(
            {
                "completion_state": "stopped",
                "proof_completion": "incomplete",
                "operation_admissibility": "blocked",
                "primary_safe_code": "unit_primary_failure",
                "finalization_safe_code": "unit_scan_failure",
            }
        )
        rows: list[c.JSON] = [
            {
                **self.artifact(),
                "exists": False,
                "bytes": None,
                "sha256": None,
                "check": "invalid",
                "completeness": "incomplete",
            },
            {
                **self.artifact(),
                "sha256": None,
                "check": "invalid",
                "completeness": "incomplete",
            },
            {**self.artifact(), "check": "match", "completeness": "incomplete"},
            {**self.artifact(), "check": "match"},
        ]
        value["artifact_metadata"] = rows
        validated = c.validate_summary(
            c.strict_json(c.encode(value)), c.B2_SUITE_CONTRACT
        )
        self.assertEqual(validated["artifact_metadata"], rows)
        self.assertEqual(validated["primary_safe_code"], "unit_primary_failure")
        self.assertEqual(validated["finalization_safe_code"], "unit_scan_failure")
        with self.assertRaises(c.Invalid):
            c.validate_summary(
                {**self.summary(), "artifact_metadata": rows}, c.B2_SUITE_CONTRACT
            )
        for index in range(3):
            broken = c.mapping(c.strict_json(c.encode(value)))
            c.mapping(c.sequence(broken["artifact_metadata"])[index])["check"] = "clear"
            with self.subTest(index=index), self.assertRaises(c.Invalid):
                c.validate_summary(broken, c.B2_SUITE_CONTRACT)

    def test_actual_summary_shape_accepts_4000_rows_and_refuses_4001(self) -> None:
        import contract as c

        value = self.summary()
        value["artifact_metadata"] = [self.artifact() for _ in range(4000)]
        self.assertEqual(
            c.validate_summary(c.strict_json(c.encode(value)), c.B2_SUITE_CONTRACT),
            value,
        )
        run = B2RunTests().run_record()
        self.assertEqual(
            c.validate_b2_record_sizes(run, value),
            {
                "run_nodes": 1825,
                "summary_nodes": 84319,
                "nonartifact_nodes": 18144,
                "combined_nodes": 86144,
            },
        )
        oversized = c.mapping(c.strict_json(c.encode(value)))
        c.mapping(c.sequence(oversized["cases"])[0])["safe_findings"] = [
            "unit_extra"
        ] * 5000
        with self.assertRaisesRegex(c.Invalid, "b2_nonartifact_node_budget"):
            c.validate_b2_record_sizes(run, oversized)
        c.mapping(c.sequence(oversized["cases"])[0])["safe_findings"] = [
            "unit_extra"
        ] * 100000
        with self.assertRaisesRegex(c.Invalid, "json_limit"):
            c.validate_b2_record_sizes(run, oversized)
        c.sequence(value["artifact_metadata"]).append(self.artifact())
        with self.assertRaisesRegex(c.Invalid, "b2_summary_artifact_rows"):
            c.validate_summary(value, c.B2_SUITE_CONTRACT)


class B2ConfiguredRemovalContractTests(unittest.TestCase):
    def test_effective_contract_is_exact_approved_substitutions(self) -> None:
        import contract as c

        root = Path(__file__).resolve().parents[3]
        path = (
            root
            / "docs"
            / (
                "phase_6g_g17af_auth0_b2_configured_encryption_key_removal_"
                "update_exact_contract_freeze.md"
            )
        )
        corrected = path.read_bytes()
        c.validate_b2u_contract_correction(corrected)
        self.assertEqual(c.sha256(corrected), c.B2U_CONTRACT_SHA256)
        self.assertEqual(len(c.B2U_CONTRACT_CORRECTIONS), 4)
        self.assertEqual(len(c.B2U_ENGINE_REPRESENTATION_CORRECTIONS), 9)
        self.assertEqual(len(c.B2U_SERIAL_CORRECTIONS), 1)
        for old, new in (
            *c.B2U_CONTRACT_CORRECTIONS,
            *c.B2U_ENGINE_REPRESENTATION_CORRECTIONS,
            *c.B2U_SERIAL_CORRECTIONS,
        ):
            with self.subTest(original=old):
                self.assertEqual(corrected.count(new.encode()), 1)
                self.assertEqual(corrected.count(old.encode()), 0)
                with self.assertRaises(c.Invalid):
                    c.validate_b2u_contract_correction(
                        corrected.replace(new.encode(), old.encode())
                    )
        for broken in (
            corrected + b"\n",
            b"\xef\xbb\xbf" + corrected,
            corrected.replace(b"\n", b"\r\n"),
            corrected.replace(b"## 3.", b"## 03.", 1),
        ):
            with self.subTest(size=len(broken)), self.assertRaises(c.Invalid):
                c.validate_b2u_contract_correction(broken)

    def test_b2u_closed_key_inventories_are_source_exact(self) -> None:
        import ast
        import inspect

        import contract as c

        def keys(function: Callable[..., Any]) -> tuple[str, ...]:
            tree = ast.parse(inspect.getsource(function))
            calls = [
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "mapping"
                and len(node.args) == 2
                and isinstance(node.args[1], ast.Tuple)
            ]
            self.assertTrue(calls)
            selected = calls[0].args[1]
            assert isinstance(selected, ast.Tuple)
            return tuple(
                str(node.value)
                for node in selected.elts
                if isinstance(node, ast.Constant)
            )

        inventories = (
            (
                c.validate_b2_response_binding,
                c.validate_b2u_response_binding,
                (
                    "case_id",
                    "stage_id",
                    "command_id",
                    "request_ordinal",
                    "route",
                    "status",
                    "request_ref",
                    "response_ref",
                    "request_sha256",
                    "response_sha256",
                    "service_revision",
                    "effect_ref",
                    "signing_form",
                    "encryption_form",
                    "flatten_target",
                ),
                ("request_index", "service_after_sha256"),
                15,
                17,
            ),
            (
                c.validate_b2_state_binding,
                c.validate_b2u_state_binding,
                (
                    "state_ref",
                    "state_sha256",
                    "backup_ref",
                    "backup_sha256",
                    "lineage",
                    "serial",
                    "client_id",
                    "signing_value",
                    "encryption_value",
                    "service_revision",
                    "checkpoint_ref",
                ),
                (),
                11,
                11,
            ),
            (
                c.validate_b2_finding,
                c.validate_b2u_finding,
                (
                    "case_id",
                    "stage_id",
                    "command_id",
                    "channel",
                    "artifact_ref",
                    "artifact_sha256",
                    "container_member",
                    "location_kind",
                    "location",
                    "origin",
                    "origin_ref",
                    "expected",
                    "disposition",
                ),
                ("occurrence_start", "occurrence_end"),
                13,
                15,
            ),
        )
        for old, new, expected, extension, old_count, new_count in inventories:
            with self.subTest(old=old.__name__, new=new.__name__):
                self.assertEqual(keys(old), expected)
                self.assertEqual(keys(new), expected + extension)
                self.assertEqual(len(set(keys(old))), old_count)
                self.assertEqual(len(set(keys(new))), new_count)
        self.assertEqual(
            keys(c.validate_b2_terminal),
            (
                "schema",
                "suite",
                "profile",
                "result",
                "proof_completion",
                "operation_admissibility",
                "source_hashes",
                "run_ref",
                "summary_ref",
                "run_sha256",
                "summary_sha256",
                "primary_safe_code",
                "finalization_safe_code",
                "settlement",
            ),
        )
        self.assertEqual(len(keys(c.validate_b2_terminal)), 14)
        self.assertEqual(len(keys(c.validate_b2u_input_binding)), 11)
        self.assertEqual(len(keys(c.validate_b2u_selector)), 3)
        self.assertEqual(len(keys(c.validate_b2u_effect)), 13)
        self.assertEqual(len(keys(c.validate_b2u_finding_manifest)), 8)
        self.assertEqual(len(keys(c.validate_b2u_manifest_ref)), 8)
        for original, current, count in (
            (c.validate_b2_stage_result, c.validate_b2u_stage_result, 23),
            (c.validate_b2_case_result, c.validate_b2u_case_result, 14),
            (c.validate_b2_terminal, c.validate_b2u_terminal, 14),
            (c.validate_b2_external_completion, c.validate_b2u_external_completion, 11),
        ):
            self.assertEqual(keys(original), keys(current))
            self.assertEqual(len(keys(current)), count)

    def test_b2u_fixed_complete_map_epochs_and_capacity(self) -> None:
        import contract as c

        selected = c.B2U_SUITE_CONTRACT
        self.assertTrue(selected.b2u)
        self.assertTrue(selected.lifecycle)
        self.assertFalse(selected.b2)
        self.assertFalse(selected.c5)
        self.assertEqual(selected.sources, c.B2_SOURCES)
        self.assertEqual(len(selected.sources), 15)
        self.assertEqual(selected.contract_blob, c.B2U_CONTRACT_BLOB)
        self.assertEqual(selected.baseline, "b03637da8f26d8a374f1534c43ef1f2b05b10ccc")
        self.assertEqual(c.selected_suite(c.B2U_SUITE), selected)
        self.assertEqual(len(c.B2U_COMMANDS), 50)
        self.assertEqual(len(c.B2U_CHECKPOINT_IDS), 52)
        self.assertEqual(len(selected.checkpoint_ids), 113)
        self.assertEqual(len(c.B2U_REQUEST_ROWS), 16)
        self.assertEqual(selected.capacity, (154, 192, 56, 17, 48, 0, 792))
        for index in range(7):
            self.assertEqual(
                c.B2U_CAPS["compatibility"][index] + c.B2U_CAPS["B2U"][index],
                selected.capacity[index],
            )
        for case in ("B2UP", "B2UH"):
            rows = [row for row in c.B2U_COMMANDS if row.case_id == case]
            self.assertEqual(len(rows), 25)
            self.assertEqual(
                [row.expected_exit for row in rows],
                [0, 0, 0, 0, 0, 2, 0, 0, 0, 0] + [0] * 5 + [2, 0, 0, 0, 0] + [0] * 5,
            )
            for row in rows:
                self.assertEqual(c.b2u_command(row.checkpoint), row)
                self.assertEqual(
                    c.b2u_epoch(row.checkpoint), 0 if row.stage in ("B", "N") else 1
                )
                self.assertEqual(c.B2U_CHECKPOINT_CASES[row.checkpoint], case)
                with self.assertRaises(c.Invalid):
                    c.b2_command(row.checkpoint)
            self.assertEqual(
                sum(len(c.B2U_WINDOWS.get(row.checkpoint, ())) for row in rows), 8
            )
            self.assertEqual(c.b2u_epoch(case + "0"), 0)
            self.assertEqual(
                tuple(c.b2u_command_cap(case + "_U_03").values()),
                (5, 4, 2, 2, 2, 0, 8),
            )
        for invalid in ("B2U", "B2UP_U_00", "B2UP_R_01", "B2UH_E_01", "B2H_U_03"):
            with self.subTest(checkpoint=invalid), self.assertRaises(c.Invalid):
                c.b2u_command(invalid)

    def test_b2u_response_closed_shape_and_all_eight_positions(self) -> None:
        import contract as c

        for (
            case,
            index,
            checkpoint,
            ordinal,
            route,
            revision,
            flatten,
        ) in c.B2U_REQUEST_ROWS:
            row = c.b2u_command(checkpoint)
            value: c.Record = {
                "case_id": case,
                "stage_id": row.stage,
                "command_id": checkpoint,
                "request_ordinal": ordinal,
                "route": route,
                "status": 201 if index == 1 else 200,
                "request_ref": case + "/inputs/request-" + str(index) + ".http",
                "response_ref": case + "/inputs/response-" + str(index) + ".http",
                "request_sha256": "1" * 64,
                "response_sha256": "2" * 64,
                "service_revision": revision,
                "effect_ref": case + "/inputs/effect-" + str(revision) + ".json",
                "signing_form": "public",
                "encryption_form": "public" if index <= 4 else "null",
                "flatten_target": flatten,
                "request_index": index,
                "service_after_sha256": "3" * 64,
            }
            with self.subTest(case=case, request=index):
                self.assertEqual(c.validate_b2u_response_binding(value), value)
                for key in value:
                    missing = dict(value)
                    del missing[key]
                    with self.subTest(missing=key), self.assertRaises(c.Invalid):
                        c.validate_b2u_response_binding(missing)
                with self.assertRaises(c.Invalid):
                    c.validate_b2u_response_binding({**value, "reserved": None})
                with self.assertRaises(c.Invalid):
                    c.validate_b2_response_binding(value)
                for key in (
                    "request_ordinal",
                    "request_index",
                    "service_revision",
                    "status",
                ):
                    with self.subTest(boolean=key), self.assertRaises(c.Invalid):
                        c.validate_b2u_response_binding({**value, key: True})
                with self.assertRaises(c.Invalid):
                    c.validate_b2u_response_binding(
                        {**value, "flatten_target": not flatten}
                    )


class B2ConfiguredRemovalResultTests(unittest.TestCase):
    def stages(self, case: str) -> list[contract.JSON]:
        import contract as c

        stages: list[c.JSON] = []
        previous: c.Record = {
            "state_ref": None,
            "state_sha256": None,
            "backup_ref": None,
            "backup_sha256": None,
            "lineage": None,
            "serial": None,
            "client_id": None,
            "signing_value": "absent_before_create",
            "encryption_value": "absent_before_create",
            "service_revision": 0,
            "checkpoint_ref": "checkpoints/" + case + "0/manifest.json",
        }
        for index, stage in enumerate(c.B2U_STAGES):
            rows = [
                row
                for row in c.B2U_COMMANDS
                if row.case_id == case and row.stage == stage
            ]
            checkpoints = ([case + "0"] if stage == "B" else []) + [
                row.checkpoint for row in rows
            ]
            http, effects = (
                (2, 1) if stage == "B" else (4, 2) if stage == "U" else (1, 0)
            )
            counts = c.b2_expected_counts(http, effects)
            counts.update({"tls_connections": http, "tls_failures": 0})
            configuration = (
                "configured_hazard" if case == "B2UH" else "public_configuration"
            )
            epoch = int(index >= 2)
            before = {
                **previous,
                "checkpoint_ref": "checkpoints/" + checkpoints[0] + "/manifest.json",
            }
            after: c.Record = {
                "state_ref": case + "/outputs/work/terraform.tfstate",
                "state_sha256": str(min(index + 1, 3)) * 64,
                "backup_ref": case + "/outputs/work/terraform.tfstate.backup"
                if index
                else None,
                "backup_sha256": str(min(index, 2)) * 64 if index else None,
                "lineage": "unit-lineage",
                "serial": (0, 1, 3, 3)[index] + 10,
                "client_id": "gmi-synthetic-client",
                "signing_value": "public",
                "encryption_value": "removed_empty_map" if epoch else configuration,
                "service_revision": 3 if epoch else 1,
                "checkpoint_ref": "checkpoints/" + checkpoints[-1] + "/manifest.json",
            }
            binding: c.Record = {
                "source_hashes": {name: "0" * 64 for name in c.B2_SOURCES},
                "fixture_sha256": "0" * 64,
                "lock_sha256": "0" * 64,
                "regular_inputs_manifest_sha256": "4" * 64,
                "configuration_sha256": c.sha256(b"null\n") if epoch else "5" * 64,
                "configuration_origin": "removed_configuration"
                if epoch
                else configuration,
                "public_material_refs": {
                    "server_certificate": case + "/inputs/server.pem",
                    "ca_certificate": case + "/inputs/ca.pem",
                },
                "channel_roles": c.b2u_channel_roles(case),
                "input_epoch": epoch,
                "generation_ref": f"inputs/b2u-configuration-{epoch}.json",
                "previous_generation_sha256": "5" * 64 if epoch else None,
            }
            offset = (0, 2, 3, 7)[index]
            hazard = case == "B2UH"
            value: c.Record = {
                "case_id": case,
                "stage_id": stage,
                "classification": c.b2u_selector(case)["classification"],
                "validity": "valid",
                "operation_result": "expected",
                "omission": "fail" if hazard else "pass",
                "admissibility": "forbidden" if hazard else "candidate_admissible",
                "control_result": "pass" if hazard else "not_applicable",
                "proof_result": "hazard_control_complete"
                if hazard
                else "normal_complete",
                "expected_exits": [c.b2_expected_exit(row) for row in rows],
                "actual_exits": [c.b2_expected_exit(row) for row in rows],
                "expected_counts": c.b2_expected_counts(http, effects),
                "observed_counts": counts,
                "uncertainties": c.b2_count_evidence(
                    counts, True, "valid", case + "_" + stage
                )[1],
                "input_binding": binding,
                "before_state": before,
                "after_state": after,
                "response_refs": [
                    case + f"/inputs/response-{number}.http"
                    for number in range(offset + 1, offset + http + 1)
                ],
                "checkpoint_refs": [
                    {
                        "checkpoint_id": checkpoint,
                        "path": "checkpoints/" + checkpoint + "/manifest.json",
                        "sha256": "6" * 64,
                        "physical_count": 1,
                        "physical_bytes": 1,
                        "sequence_start": number,
                        "sequence_end": number + 1,
                        "complete": True,
                    }
                    for number, checkpoint in enumerate(checkpoints)
                ],
                "finding_refs": [
                    "checkpoints/" + row.checkpoint + "/findings.json" for row in rows
                ],
                "artifact_completeness": "complete",
                "primary_safe_code": None,
                "finalization_safe_code": None,
            }
            c.validate_b2u_stage_result(value, case, stage)
            stages.append(value)
            previous = after
        return stages

    def case_result(self, case: str) -> contract.Record:
        import contract as c

        counts = c.b2_expected_counts(8, 3)
        counts.update({"tls_connections": 8, "tls_failures": 0})
        hazard = case == "B2UH"
        return {
            "case_id": case,
            "classification": c.b2u_selector(case)["classification"],
            "stages": self.stages(case),
            "validity": "valid",
            "omission": "fail" if hazard else "pass",
            "admissibility": "forbidden" if hazard else "candidate_admissible",
            "control_result": "pass" if hazard else "not_applicable",
            "proof_result": "hazard_control_complete" if hazard else "normal_complete",
            "artifact_completeness": "complete",
            "expected_counts": c.b2_expected_counts(8, 3),
            "observed_counts": counts,
            "uncertainties": c.b2_count_evidence(counts, True, "valid", case)[1],
            "primary_safe_code": None,
            "finalization_safe_code": None,
        }

    def test_complete_eight_stage_records_closed_fields_and_actual_counts(self) -> None:
        import copy

        import contract as c

        for case in c.B2U_CASES:
            result = self.case_result(case)
            self.assertEqual(c.validate_b2u_case_result(result, case), result)
            for key in result:
                missing = dict(result)
                del missing[key]
                with self.subTest(case=case, missing=key), self.assertRaises(c.Invalid):
                    c.validate_b2u_case_result(missing, case)
            for stage in c.sequence(result["stages"]):
                current = c.mapping(stage)
                for key in current:
                    missing = dict(current)
                    del missing[key]
                    with (
                        self.subTest(stage=current["stage_id"], missing=key),
                        self.assertRaises(c.Invalid),
                    ):
                        c.validate_b2u_stage_result(
                            missing, case, c.string(current["stage_id"])
                        )
                with self.assertRaises(c.Invalid):
                    c.validate_b2_stage_result(
                        current, case, c.string(current["stage_id"])
                    )
            changed = copy.deepcopy(result)
            stage_u = c.mapping(c.sequence(changed["stages"])[2])
            c.mapping(stage_u["observed_counts"])["effects"] = 1
            with self.assertRaises(c.Invalid):
                c.validate_b2u_case_result(changed, case)
            changed = copy.deepcopy(result)
            stage_v = c.mapping(c.sequence(changed["stages"])[3])
            c.mapping(stage_v["input_binding"])["previous_generation_sha256"] = "7" * 64
            with self.assertRaises(c.Invalid):
                c.validate_b2u_case_result(changed, case)
            if case == "B2UH":
                for stage in c.sequence(result["stages"]):
                    current = c.mapping(stage)
                    for field, wrong in (
                        ("omission", "pass"),
                        ("control_result", "blocked"),
                        ("admissibility", "candidate_admissible"),
                    ):
                        with self.subTest(field=field), self.assertRaises(c.Invalid):
                            c.validate_b2u_stage_result(
                                {**current, field: wrong},
                                case,
                                c.string(current["stage_id"]),
                            )


class B2ConfiguredRemovalLedgerTests(unittest.TestCase):
    def fixture(self, root: Path) -> tuple[Path, Path]:
        import contract as c

        path, bundle = LifecycleContractTests().ledger_fixture(root)
        path.write_bytes(c.encode(c.empty_budget(c.B2U_SUITE_CONTRACT)))
        return path, bundle

    def test_113_seals_and_both_admission_prefixes_remain_unsettled_without_evidence(
        self,
    ) -> None:
        import time
        from unittest.mock import patch

        import contract as c
        from isolation import Journal

        suite = c.B2U_SUITE_CONTRACT
        for q2_length in (8, 10):
            with (
                self.subTest(q2_length=q2_length),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder)
                path, bundle = self.fixture(root)
                with patch.object(
                    c,
                    "QUALIFIED_BUNDLE_HASH",
                    c.sha256((bundle / "bundle.json").read_bytes()),
                ):
                    ledger = c.BudgetLedger(path, suite)
                    try:
                        ledger.reserve(
                            "unit-b2u",
                            root / "run",
                            {name: "0" * 64 for name in c.B2_SOURCES},
                            bundle,
                        )
                        assert ledger.current is not None
                        zeros: c.Record = {key: 0 for key in c.BUDGET_FIELDS}
                        for case, names in (
                            ("Q0", ("probe",)),
                            ("Q1", c.COMMAND_IDS),
                            ("Q2", c.COMMAND_IDS[:q2_length]),
                        ):
                            for name in names:
                                checkpoint = case + "_" + name
                                ledger.admit_command(case, checkpoint)
                                ledger.complete_command(
                                    checkpoint,
                                    {
                                        "command_id": name,
                                        "exit": 0,
                                        "signal": None,
                                        "not_started": False,
                                    },
                                )
                        journals: dict[str, Journal] = {}
                        for checkpoint in suite.checkpoint_ids:
                            if checkpoint in ("LC0", "C5C0", "B2UP0", "B2UH0"):
                                ledger.seal_checkpoint(
                                    checkpoint, "1" * 64, zeros, "2" * 64
                                )
                                continue
                            command: c.B2Command | c.LifecycleCommand | c.C5Command
                            if checkpoint in c.B2U_CHECKPOINT_CASES:
                                command = c.b2u_command(checkpoint)
                                case = command.case_id
                            elif checkpoint in c.CHECKPOINT_IDS:
                                case, command = "LC", c.lifecycle_command(checkpoint)
                            else:
                                case, command = "C5C", c.c5_command(checkpoint)
                            if case not in journals:
                                journals[case] = Journal(
                                    root / (case + ".jsonl"),
                                    "unit-b2u",
                                    case,
                                    "supervisor",
                                    "family",
                                    None,
                                    None,
                                    suite=suite,
                                )
                            journal = journals[case]
                            ledger.admit_command(case, checkpoint)
                            with self.assertRaises(c.Invalid):
                                ledger.admit_command(case, checkpoint)
                            journal.ready(command.command, checkpoint)
                            event = journal.event("ipc_open", connection=checkpoint)
                            self.assertTrue(ledger.observe(event))
                            self.assertFalse(ledger.observe(event))
                            outcome: c.Record = {
                                "command_id": checkpoint,
                                "exit": command.expected_exit,
                                "signal": None,
                                "not_started": False,
                            }
                            ledger.seal_checkpoint(
                                checkpoint,
                                "1" * 64,
                                zeros,
                                "2" * 64,
                                actual_exit=None if case == "LC" else outcome,
                            )
                        for journal in journals.values():
                            journal.seal()
                        self.assertEqual(
                            len(c.sequence(ledger.current["checkpoint_admissions"])),
                            120 + q2_length,
                        )
                        self.assertEqual(
                            list(c.mapping(ledger.current["checkpoint_manifests"])),
                            list(suite.checkpoint_ids),
                        )
                        self.assertEqual(ledger.current["reserved"], suite.limits)
                        self.assertEqual(
                            c.mapping(
                                c.mapping(ledger.current["group_observed"])["B2U"]
                            )["plugin_connections"],
                            50,
                        )
                        with self.assertRaisesRegex(
                            c.Invalid, "b2u_requires_complete_b2u"
                        ):
                            ledger.complete(dict(ledger.counts))
                        with self.assertRaises(c.Invalid):
                            ledger.complete_b2(
                                dict(ledger.counts), deadline=time.monotonic() + 5
                            )
                        ledger.quarantine()
                        completion = c.validate_b2u_external_completion(
                            ledger.current["completion"]
                        )
                        self.assertEqual(completion["reserved"], suite.limits)
                        self.assertIsNone(completion["observed"])
                        self.assertEqual(completion["status"], "quarantined")
                    finally:
                        ledger.close()
                    with self.assertRaises(c.Invalid):
                        c.BudgetLedger(path, suite)

    def test_fifth_zero_command_ipc_is_charged_then_quarantined(self) -> None:
        from unittest.mock import patch

        import contract as c
        from isolation import Journal

        suite = c.B2U_SUITE_CONTRACT
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path, bundle = self.fixture(root)
            with patch.object(
                c,
                "QUALIFIED_BUNDLE_HASH",
                c.sha256((bundle / "bundle.json").read_bytes()),
            ):
                ledger = c.BudgetLedger(path, suite)
                try:
                    ledger.reserve(
                        "unit-b2u",
                        root / "run",
                        {name: "0" * 64 for name in c.B2_SOURCES},
                        bundle,
                    )
                    assert ledger.current is not None
                    checkpoint = "B2UP_B_01"
                    position = suite.checkpoint_ids.index(checkpoint)
                    ledger.current["checkpoint_manifests"] = {
                        name: "1" * 64 for name in suite.checkpoint_ids[:position]
                    }
                    ledger.admit_command("B2UP", checkpoint)
                    journal = Journal(
                        root / "supervisor.jsonl",
                        "unit-b2u",
                        "B2UP",
                        "supervisor",
                        "family",
                        None,
                        None,
                        suite=suite,
                    )
                    journal.ready("version", checkpoint)
                    for index in range(4):
                        ledger.observe(
                            journal.event("ipc_open", connection="unit-" + str(index))
                        )
                    with self.assertRaisesRegex(
                        c.Invalid, "b2u_command_budget_exceeded"
                    ):
                        ledger.observe(journal.event("ipc_open", connection="unit-4"))
                    self.assertEqual(ledger.counts["plugin_connections"], 5)
                    self.assertEqual(
                        c.mapping(c.mapping(ledger.current["group_observed"])["B2U"])[
                            "plugin_connections"
                        ],
                        5,
                    )
                    ledger.quarantine()
                    self.assertEqual(ledger.current["reserved"], suite.limits)
                    self.assertEqual(
                        ledger.current["conservative_consumption"], suite.limits
                    )
                    self.assertEqual(
                        c.mapping(
                            c.sequence(ledger.current["checkpoint_admissions"])[0]
                        )["status"],
                        "admitted",
                    )
                    journal.seal()
                finally:
                    ledger.close()


class B2ConfiguredRemovalRecordTests(unittest.TestCase):
    """Record-shape models; the full worker and physical scale gates are separate."""

    def test_final_inventory_binds_only_four_initial_registry_owners(self) -> None:
        import time

        import contract as c
        from isolation import write_private

        valid = (
            "checkpoints/initial-registry.json",
            "checkpoints/C5C-initial-registry.json",
            "checkpoints/B2UP-initial-registry.json",
            "checkpoints/B2UH-initial-registry.json",
            "checkpoints/B2UP_N_05/manifest.json",
            "checkpoints/B2UH_V_05/findings.json",
        )
        invalid = (
            "checkpoints",
            "checkpoints/B2U-initial-registry.json",
            "checkpoints/B2M-initial-registry.json",
            "checkpoints/unknown.json",
            "checkpoints/B2U_N_05/manifest.json",
            "checkpoints/B2UH_V_06/manifest.json",
        )
        for name in (*valid, *invalid):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                write_private(path, b"{}\n")
                if name in valid:
                    self.assertEqual(
                        c.b2u_final_inventory(
                            root,
                            root / "unused-bundle",
                            deadline=time.monotonic() + 120.0,
                        ),
                        {name: {"bytes": 3, "sha256": c.sha256(b"{}\n")}},
                    )
                else:
                    with self.assertRaisesRegex(
                        c.Invalid, "b2u_final_checkpoint_owner"
                    ):
                        c.b2u_final_inventory(
                            root,
                            root / "unused-bundle",
                            deadline=time.monotonic() + 120.0,
                        )

    def run_record(self) -> contract.Record:
        import contract as c

        value = B2RunTests().run_record()
        suite = c.B2U_SUITE_CONTRACT
        for field in ("checkpoint_ids", "checkpoint_manifests"):
            del value["b2_" + field]
        value.update(
            {
                "schema": suite.run_schema,
                "evidence_profile": suite.profile,
                "suite": suite.suite,
                "source_commit": suite.baseline,
                "case_ids": list(suite.cases),
                "budgets": c.suite_budgets(suite),
                "b2u_checkpoint_ids": list(c.B2U_CHECKPOINT_IDS),
                "b2u_checkpoint_manifests": {
                    name: "2" * 64 for name in c.B2U_CHECKPOINT_IDS
                },
                "case_endpoints": {
                    case: value["endpoint"] for case in ("C5C", *c.B2U_CASES)
                },
                "artifact_expectations": {case: [] for case in suite.cases},
                "isolation_check_results": c.sequence(value["isolation_check_results"])[
                    : len(suite.cases)
                ],
            }
        )
        c.mapping(value["grant_binding"]).update(
            {
                "grant": suite.grant,
                "baseline": suite.baseline,
                "contract_blob": suite.contract_blob,
            }
        )
        return value

    def summary(self) -> contract.Record:
        import contract as c

        value = B2SummaryTests().summary()
        suite = c.B2U_SUITE_CONTRACT
        old_results = c.sequence(value.pop("b2_results"))
        new_results: list[c.JSON] = [
            B2ConfiguredRemovalResultTests().case_result(case) for case in c.B2U_CASES
        ]
        value.update(
            {
                "schema": suite.summary_schema,
                "evidence_profile": suite.profile,
                "suite": suite.suite,
                "source_commit": suite.baseline,
                "b2u_results": new_results,
                "finding_manifest_refs": [
                    "checkpoints/" + row.checkpoint + "/findings.json"
                    for row in c.B2U_COMMANDS
                ],
            }
        )
        counts = c.mapping(c.mapping(value["totals"])["request_counts"])
        for field in c.COUNTERS:
            if field not in c.CLIENT_COUNTERS:
                counts[field] = (
                    c.integer(counts[field])
                    - sum(
                        c.integer(c.mapping(c.mapping(row)["observed_counts"])[field])
                        for row in old_results
                    )
                    + sum(
                        c.integer(c.mapping(c.mapping(row)["observed_counts"])[field])
                        for row in new_results
                    )
                )
        c.mapping(value["grant_status"]).update(
            {
                "reserved": dict(suite.limits),
                "conservative_consumption": dict(suite.limits),
                "observed": {
                    field: 130 if field == "plugin_connections" else counts[field]
                    for field in c.BUDGET_FIELDS
                },
            }
        )
        return value

    def test_exact_record_shapes_and_all_114_manifest_prefixes(self) -> None:
        import contract as c

        suite = c.B2U_SUITE_CONTRACT
        complete = self.run_record()
        self.assertEqual(len(complete), 25)
        self.assertEqual(
            c.validate_run(c.strict_json(c.encode(complete)), suite), complete
        )
        for length in range(114):
            with self.subTest(length=length):
                value = self.run_record()
                selected = set(suite.checkpoint_ids[:length])
                owners = {
                    c.B2U_CHECKPOINT_CASES.get(name, "C5C")
                    for name in selected
                    if name not in c.CHECKPOINT_IDS
                }
                for field in (
                    "checkpoint_manifests",
                    "compatibility_c5_checkpoint_manifests",
                    "b2u_checkpoint_manifests",
                ):
                    value[field] = {
                        name: digest
                        for name, digest in c.mapping(value[field]).items()
                        if name in selected
                    }
                value.update(
                    {
                        "completion_state": "stopped",
                        "proof_completion": "incomplete",
                        "operation_admissibility": "blocked",
                        "primary_safe_code": "unit_prefix",
                        "case_endpoints": {case: value["endpoint"] for case in owners},
                        "isolation_check_results": c.sequence(
                            value["isolation_check_results"]
                        )[: 10 + len(owners)],
                    }
                )
                self.assertEqual(
                    c.validate_run(c.strict_json(c.encode(value)), suite), value
                )
        summary = self.summary()
        self.assertEqual(len(summary), 21)
        self.assertEqual(
            c.validate_summary(c.strict_json(c.encode(summary)), suite), summary
        )
        self.assertEqual(len(c.sequence(summary["finding_manifest_refs"])), 50)
        counts = c.mapping(c.mapping(summary["totals"])["request_counts"])
        self.assertEqual((counts["received"], counts["effects"]), (56, 17))
        for old in (
            c.LEGACY_CONTRACT,
            c.LIFECYCLE_SUITE_CONTRACT,
            c.C5_SUITE_CONTRACT,
            c.B2_SUITE_CONTRACT,
        ):
            with self.subTest(old=old.profile), self.assertRaises(c.Invalid):
                c.validate_run(complete, old)
            with self.subTest(old_summary=old.profile), self.assertRaises(c.Invalid):
                c.validate_summary(summary, old)

    def test_mixed_graph_keys_owners_counts_and_budgets_fail_closed(self) -> None:
        import contract as c

        suite = c.B2U_SUITE_CONTRACT
        changes: tuple[tuple[str, c.JSON], ...] = (
            ("b2_checkpoint_ids", list(c.B2_CHECKPOINT_IDS)),
            ("b2u_checkpoint_ids", list(c.B2_CHECKPOINT_IDS)),
            ("b2u_checkpoint_manifests", {"B2U": "1" * 64}),
            ("budgets", c.suite_budgets(c.B2_SUITE_CONTRACT)),
            (
                "case_endpoints",
                {
                    "C5C": self.run_record()["endpoint"],
                    "B2U": self.run_record()["endpoint"],
                },
            ),
        )
        for key, replacement in changes:
            with self.subTest(key=key), self.assertRaises(c.Invalid):
                c.validate_run({**self.run_record(), key: replacement}, suite)
        for defect in (
            "old_key",
            "old_result",
            "wrong_effects",
            "hazard_admitted",
            "foreign_epoch",
            "unknown_field",
        ):
            value = self.summary()
            results = c.sequence(value["b2u_results"])
            if defect == "old_key":
                value["b2_results"] = value.pop("b2u_results")
            elif defect == "old_result":
                results[0] = B2ResultTests().case("B2C")
            elif defect == "wrong_effects":
                c.mapping(c.mapping(value["totals"])["request_counts"])["effects"] = 16
            elif defect == "hazard_admitted":
                c.mapping(results[1])["admissibility"] = "candidate_admissible"
            elif defect == "foreign_epoch":
                stages = c.sequence(c.mapping(results[0])["stages"])
                c.mapping(c.mapping(stages[2])["input_binding"])["input_epoch"] = 0
            else:
                value["input_epoch"] = 1
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                c.validate_summary(value, suite)

    def test_actual_encoded_4000_rows_keep_node_margin_without_projection(self) -> None:
        import contract as c

        value = self.summary()
        value["artifact_metadata"] = [B2SummaryTests().artifact() for _ in range(4000)]
        run = self.run_record()
        sizes = c.validate_b2u_record_sizes(run, value)
        self.assertLessEqual(sizes["nonartifact_nodes"], 20000)
        self.assertLessEqual(sizes["combined_nodes"], 88000)
        with self.assertRaises(c.Invalid):
            c.validate_b2_record_sizes(run, value)
        c.sequence(value["artifact_metadata"]).append(B2SummaryTests().artifact())
        with self.assertRaisesRegex(c.Invalid, "b2_summary_artifact_rows"):
            c.validate_b2u_record_sizes(run, value)
        value["artifact_metadata"] = []
        c.mapping(c.sequence(value["cases"])[0])["safe_findings"] = [
            "unit_extra"
        ] * 20000
        with self.assertRaisesRegex(c.Invalid, "b2_nonartifact_node_budget"):
            c.validate_b2u_record_sizes(run, value)


class B2ConfiguredRemovalBudgetShapeTests(unittest.TestCase):
    """Preserve the frozen budget keys and select only the finite new limits."""

    def test_exact_finite_budget_keys_and_new_lower_caps(self) -> None:
        import contract as c

        old = c.suite_budgets(c.B2_SUITE_CONTRACT)
        current = c.suite_budgets(c.B2U_SUITE_CONTRACT)

        def renamed(key: str) -> str:
            return "b2u_" + key[3:] if key.startswith("b2_") else key

        self.assertEqual(set(current), {renamed(key) for key in old})
        prior_limits, limits = c.mapping(old["limits"]), c.mapping(current["limits"])
        self.assertEqual(set(limits), {renamed(key) for key in prior_limits})
        changed = {
            "suite_seconds": 2400,
            "suite_bytes": 1152 * 1048576,
            "b2u_group_seconds": 600,
            "b2u_group_bytes": 256 * 1048576,
        }
        self.assertEqual(
            limits,
            {
                renamed(key): changed.get(renamed(key), value)
                for key, value in prior_limits.items()
            },
        )
        self.assertEqual(
            c.mapping(current["aggregate"]),
            dict(zip(c.BUDGET_FIELDS, (154, 192, 56, 17, 48, 0, 792), strict=True)),
        )
        self.assertEqual(
            c.mapping(current["B2"]),
            dict(zip(c.BUDGET_FIELDS, (36, 28, 20, 6, 20, 0, 256), strict=True)),
        )
        self.assertEqual(set(c.mapping(current["b2u_cases"])), {"B2UP", "B2UH"})
        self.assertEqual(
            set(c.mapping(current["b2u_stages"])),
            {case + "_" + stage for case in c.B2U_CASES for stage in c.B2U_STAGES},
        )
        for key in ("Q", "LC", "C5C", "c5c_stages", "compatibility", "stages"):
            self.assertEqual(current[key], old[key])
        for case in c.B2U_CASES:
            self.assertEqual(
                c.mapping(c.mapping(current["b2u_stages"])[case + "_U"]),
                dict(zip(c.BUDGET_FIELDS, (8, 6, 4, 2, 4, 0, 40), strict=True)),
            )


class B2ConfiguredRemovalCheckpointTests(unittest.TestCase):
    """Every checkpoint binds the new epoch and exact service revision graph."""

    def checkpoint(self, checkpoint: str) -> contract.Record:
        import contract as c

        case = c.B2U_CHECKPOINT_CASES[checkpoint]
        order = [
            name
            for name in c.B2U_CHECKPOINT_IDS
            if c.B2U_CHECKPOINT_CASES[name] == case
        ]
        row = None if checkpoint == case + "0" else c.b2u_command(checkpoint)
        stage = "B" if row is None else row.stage
        stages = [
            c.mapping(item) for item in B2ConfiguredRemovalResultTests().stages(case)
        ]
        template = stages[c.B2U_STAGES.index(stage)]
        old_checkpoint = (
            "B2P0"
            if row is None
            else "B2P_"
            + ("R" if stage in ("U", "V") else stage)
            + "_"
            + checkpoint[-2:]
        )
        value = B2CheckpointTests().checkpoint(old_checkpoint)
        position = order.index(checkpoint)
        boundaries = [
            order.index(case + suffix) for suffix in ("_B_08", "_N_03", "_U_03")
        ]

        def state(inclusive: bool) -> c.Record:
            passed = sum(
                position > boundary or (inclusive and position == boundary)
                for boundary in boundaries
            )
            original = (
                stages[0]["before_state"]
                if passed == 0
                else stages[passed - 1]["after_state"]
            )
            return {
                **c.mapping(original),
                "checkpoint_ref": "checkpoints/" + checkpoint + "/manifest.json",
            }

        def service(bound: c.Record) -> c.Record:
            revision = c.integer(bound["service_revision"])
            return {
                "exists": revision > 0,
                "revision": revision,
                "method": "client_secret_post" if revision else None,
                "secret_channel": "G" if revision else None,
                "state_sha256": "5" * 64 if revision else None,
                "effect_refs": [
                    "effect-" + str(index) for index in range(1, revision + 1)
                ],
            }

        before, after = state(False), state(True)
        responses: list[c.JSON] = [
            {
                "case_id": case,
                "stage_id": stage,
                "command_id": checkpoint,
                "request_ordinal": ordinal,
                "route": route,
                "status": 201 if index == 1 else 200,
                "request_ref": case + f"/inputs/request-{index}.http",
                "response_ref": case + f"/inputs/response-{index}.http",
                "request_sha256": "6" * 64,
                "response_sha256": "7" * 64,
                "service_revision": revision,
                "effect_ref": case + f"/inputs/effect-{revision}.json",
                "signing_form": "public",
                "encryption_form": "public" if index <= 4 else "null",
                "flatten_target": flatten,
                "request_index": index,
                "service_after_sha256": "5" * 64,
            }
            for owner, index, command, ordinal, route, revision, flatten in c.B2U_REQUEST_ROWS
            if owner == case and command == checkpoint
        ]
        provider_ran = position >= order.index(case + "_B_04")
        counts = c.counters(provider_ran)
        for field in ("received", "admitted", "completed", "tls_connections"):
            counts[field] = len(responses)
        counts["effects"] = c.integer(after["service_revision"]) - c.integer(
            before["service_revision"]
        )
        hazard = case == "B2UH"
        injected = hazard and position >= order.index(case + "_B_06")
        value.update(
            {
                "schema": "b2u_checkpoint_v1",
                "evidence_profile": c.B2U_PROFILE,
                "case_id": case,
                "checkpoint_id": checkpoint,
                "stage_id": "initial" if row is None else stage,
                "b2_selector": c.b2u_selector(case),
                "input_binding": template["input_binding"],
                "starting_state": before,
                "ending_state": after,
                "service_before": service(before),
                "service_after": service(after),
                "commands": []
                if row is None
                else [
                    {
                        "expected": c.b2_expected_exit(row),
                        "actual": c.b2_expected_exit(row),
                    }
                ],
                "response_observations": responses,
                "counts": counts,
                "uncertainty": c.b2_count_evidence(
                    counts, provider_ran, "valid", checkpoint
                )[1],
                "omission": "fail" if hazard else "pass",
                "admissibility": "forbidden" if hazard else "candidate_admissible",
                "control_result": "pass"
                if injected
                else "blocked"
                if hazard
                else "not_applicable",
                "proof_result": "hazard_control_complete"
                if injected
                else "not_started"
                if hazard
                else "normal_complete",
                "finding_manifest_refs": []
                if row is None
                else ["checkpoints/" + checkpoint + "/findings.json"],
            }
        )
        artifact = c.mapping(c.sequence(value["artifacts"])[0])
        artifact["original_path"] = case + "/outputs/work/main.tf"
        artifact["copy_path"] = "checkpoints/" + checkpoint + "/outputs/work/main.tf"
        return value

    def test_all_boundaries_reject_wrong_epoch_graph_and_old_profile(self) -> None:
        import copy

        import contract as c

        for checkpoint in c.B2U_CHECKPOINT_IDS:
            with self.subTest(checkpoint=checkpoint):
                value = self.checkpoint(checkpoint)
                self.assertEqual(
                    c.validate_b2u_checkpoint(c.strict_json(c.encode(value))), value
                )
                self.assertEqual(
                    c.validate_checkpoint(value, suite=c.B2U_SUITE_CONTRACT), value
                )
                with self.assertRaises(c.Invalid):
                    c.validate_b2_checkpoint(value)
                for field in value:
                    bad = copy.deepcopy(value)
                    del bad[field]
                    with self.subTest(missing=field), self.assertRaises(c.Invalid):
                        c.validate_b2u_checkpoint(bad)
        for case in c.B2U_CASES:
            value = self.checkpoint(case + "_U_03")
            self.assertEqual(c.mapping(value["counts"])["effects"], 2)
            self.assertEqual(c.mapping(value["service_before"])["revision"], 1)
            self.assertEqual(c.mapping(value["service_after"])["revision"], 3)
            for field, replacement in (
                ("schema", "b2_checkpoint_v1"),
                ("evidence_profile", c.B2_PROFILE),
                ("stage_id", "R"),
                ("b2_selector", c.b2_selector("B2H")),
                (
                    "input_binding",
                    c.mapping(B2ConfiguredRemovalResultTests().stages(case)[1])[
                        "input_binding"
                    ],
                ),
                ("service_after", value["service_before"]),
                (
                    "response_observations",
                    c.sequence(value["response_observations"])[:2],
                ),
            ):
                with self.subTest(case=case, field=field), self.assertRaises(c.Invalid):
                    c.validate_b2u_checkpoint({**value, field: replacement})

    def test_unobserved_exit_keeps_cause_and_known_failure(self) -> None:
        import copy

        import contract as c

        value = self.checkpoint("B2UH_U_03")
        value.update(
            {
                "validity": "invalid",
                "operation_result": "blocked",
                "omission": "fail",
                "control_result": "blocked",
                "proof_result": "invalid",
                "completion_state": "stopped",
                "sealed": False,
                "primary_safe_code": "unit_exit_unavailable",
                "finalization_safe_code": "unit_final_scan_unavailable",
            }
        )
        c.mapping(c.mapping(c.sequence(value["commands"])[0])["actual"])["exit"] = None
        value["uncertainty"] = c.sequence(value["uncertainty"]) + [
            {
                "field": "actual_exit",
                "scope": "B2UH_U_03",
                "reason": "required_evidence_unavailable",
            }
        ]
        self.assertEqual(c.validate_b2u_checkpoint(value), value)
        for field, replacement in (
            ("primary_safe_code", None),
            ("operation_result", "expected"),
            ("sealed", True),
        ):
            with self.subTest(field=field), self.assertRaises(c.Invalid):
                c.validate_b2u_checkpoint({**value, field: replacement})
        observed = copy.deepcopy(value)
        c.mapping(c.mapping(c.sequence(observed["commands"])[0])["actual"])["exit"] = 1
        observed["operation_result"] = "unexpected"
        observed["uncertainty"] = c.sequence(observed["uncertainty"])[:-1]
        self.assertEqual(c.validate_b2u_checkpoint(observed), observed)
        self.assertEqual(observed["omission"], "fail")


class B2ConfiguredRemovalParentTests(unittest.TestCase):
    """Exercise parent projections, original bindings and seal authority."""

    def flow_cache(self, root: Path, case: str) -> dict[str, dict[str, bytes]]:
        """Supply independent engine bytes to the existing worker/parent fixture."""
        import copy
        import io
        import zipfile

        from test_artifact_scan import (
            B2BinarySemanticTests,
            B2ConfiguredRemovalPlanTests,
            B2ConfiguredRemovalStateTests,
        )

        import contract as c

        c.choice(case, c.B2U_CASES)
        old_case = "B2C" if case == "B2UP" else "B2H"
        fixture = B2ParentAdmissionTests()
        cache: dict[str, dict[str, bytes]] = {}
        for stage in ("B", "N"):
            folder = root / ("fixture-" + stage)
            if stage == "B":
                fixture.originals(folder, old_case)
            else:
                fixture.read_originals(folder, old_case, stage)
            outputs = folder / old_case / "outputs"
            cache[stage] = {
                path.relative_to(outputs).as_posix(): path.read_bytes()
                for path in outputs.rglob("*")
                if path.is_file()
            }
            cache[stage]["work/" + c.B2U_PLAN_FILES[stage]] = cache[stage].pop(
                "work/" + c.B2_PLAN_FILES[stage]
            )
        template: Any = c.strict_json(cache["N"]["capture/N/show_plan.stdout"])
        mask = template["prior_state"]["values"]["root_module"]["resources"][0][
            "sensitive_values"
        ]
        schema = cache["B"]["capture/B/schema.stdout"]
        binary_fixture = B2BinarySemanticTests()
        field, packed = binary_fixture.protobuf_field, binary_fixture.packed
        with zipfile.ZipFile(
            io.BytesIO(cache["B"]["work/" + c.B2U_PLAN_FILES["B"]])
        ) as archive:
            inherited = {name: archive.read(name) for name in archive.namelist()}
        state_fixture = B2ConfiguredRemovalStateTests()
        for stage in ("U", "V"):
            show: Any = B2ConfiguredRemovalPlanTests().plan(case, stage)[0]
            show["timestamp"] = template["timestamp"]
            for holder in (show["planned_values"], show["prior_state"]["values"]):
                for resource in holder.get("root_module", {}).get("resources", []):
                    resource["sensitive_values"] = copy.deepcopy(mask)
            for resource in show["resource_changes"]:
                for name in ("before_sensitive", "after_sensitive"):
                    resource["change"][name] = copy.deepcopy(mask)
            previous = state_fixture.state(
                case, "N" if stage == "U" else "U", 2 if stage == "U" else 4
            )
            binary = field(1, 3) + field(14, c.TF_VERSION.encode()) + field(26, 1)
            binary += field(21, show["timestamp"].encode()) + field(
                28, b"provisioning_token"
            )
            binary += field(25, 1) if stage == "U" else field(17, 2)
            for name, value in show["variables"].items():
                raw_value = value["value"]
                kind = b'"string"' if isinstance(raw_value, str) else b'"dynamic"'
                payload = packed(None if raw_value is None else [kind, raw_value])
                binary += field(
                    2, field(1, name.encode()) + field(2, field(1, payload))
                )
            binary += field(
                13,
                field(1, b"local")
                + field(3, b"default")
                + field(2, field(1, packed({"path": None, "workspace_dir": None}))),
            )
            for resource in show["resource_changes"]:
                detail = resource["change"]
                change = field(1, 3)
                change += b"".join(
                    field(2, field(1, packed(detail[name])))
                    for name in ("before", "after")
                )
                for number in (3, 4):
                    for name in ("encryption_key", "signing_keys"):
                        change += field(number, field(1, field(1, name.encode())))
                binary += field(
                    3,
                    field(8, b'provider["registry.terraform.io/auth0/auth0"]')
                    + field(9, change)
                    + field(10, b'{"_new_extra_shim":{}}')
                    + field(13, b"auth0_client.synthetic"),
                )
            members = {
                **inherited,
                "tfplan": binary,
                "tfstate": c.encode(previous),
                "tfstate-prev": c.encode({**previous, "serial": 0, "lineage": ""}),
            }
            archive_bytes = io.BytesIO()
            with zipfile.ZipFile(
                archive_bytes, "w", compression=zipfile.ZIP_STORED
            ) as archive:
                for name, raw in members.items():
                    archive.writestr(name, raw)
            cache[stage] = {
                "work/" + c.B2U_PLAN_FILES[stage]: archive_bytes.getvalue(),
                "capture/" + stage + "/show_plan.stdout": c.encode(show),
                "capture/B/schema.stdout": schema,
            }
        return cache

    def prepare_scale_cases(self, model: dict[str, Any]) -> None:
        """Build bounded upstream scale models; native and worker evidence stay separate."""
        from test_artifact_scan import B2ConfiguredRemovalStateTests

        import contract as c
        from artifact_scan import Scanner, b2u_response_observation
        from isolation import input_role, write_private
        from synthetic_api import (
            B2API,
            CLIENT_PATH,
            b2_create_request,
            b2u_typed_request,
        )

        evidence = cast(Path, model["evidence"])
        registries: dict[str, c.Record] = {}
        channels_by_case: dict[str, dict[str, str]] = {}
        for case in c.B2U_CASES:
            inputs, outputs = evidence / case / "inputs", evidence / case / "outputs"
            inputs.mkdir(mode=0o700)
            channels = B2ConfiguredRemovalStateTests().channels(case)
            for channel in ("T", "G"):
                channels[channel] = (
                    "gmi_" + channel + "_" + c.sha256((case + channel).encode())[:48]
                )
            channels_by_case[case] = channels
            api = cast(
                B2API,
                B2ConfiguredRemovalAPITests().fixture(
                    inputs,
                    case,
                    channels=channels,
                    certificate="public-server",
                    ca_certificate="public-ca",
                ),
            )
            assert api.configuration is not None
            for filename, data in (
                (
                    "synthetic-inputs.json",
                    c.encode({name: value for name, value in channels.items()}),
                ),
                ("endpoint.json", c.encode(model["run"]["endpoint"])),
                ("server.pem", b"public-server"),
                ("ca.pem", b"public-ca"),
            ):
                write_private(inputs / filename, data)
            fixture_root = cast(Path, model["root"]) / ("scale-fixtures-" + case)
            fixture_root.mkdir(mode=0o700)
            cache = self.flow_cache(fixture_root, case)
            births: dict[str, str] = {}
            previous_registry: c.Record | None = None
            progressive: dict[str, bytes] = {
                "work/main.tf": (outputs / "work/main.tf").read_bytes()
            }
            for checkpoint in (
                name
                for name in c.B2U_CHECKPOINT_IDS
                if c.B2U_CHECKPOINT_CASES[name] == case
            ):
                record = model["records"][checkpoint]
                row = None if checkpoint == case + "0" else c.b2u_command(checkpoint)
                responses: list[c.JSON] = []
                if row is not None:
                    if checkpoint == case + "_U_01":
                        write_private(inputs / "b2u-configuration-1.json", b"null\n")
                        births["b2u-configuration-1.json"] = checkpoint
                    api.open_window(checkpoint)
                    api.journal.checkpoint = checkpoint
                    for step in c.B2U_WINDOWS.get(checkpoint, ()):
                        method = (
                            "POST"
                            if step == "CREATE"
                            else "GET"
                            if step == "FULL"
                            else "PATCH"
                        )
                        target = "/api/v2/clients" if step == "CREATE" else CLIENT_PATH
                        body = (
                            c.encode(b2_create_request(api.configuration))
                            if step == "CREATE"
                            else c.encode({"encryption_key": None})
                            if step == "NULLABLE"
                            else c.encode(b2u_typed_request())
                            if step == "TYPED"
                            else b""
                        )
                        index = api.step + 1
                        request = inputs / f"request-{index}.http"
                        response = inputs / f"response-{index}.http"
                        write_private(
                            request,
                            (
                                f"{method} {target} HTTP/1.1\r\nHost: 127.0.0.1:12345\r\nAuthorization: Bearer {channels['T']}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
                            ).encode()
                            + body,
                        )
                        api.counts["received"] += 1
                        api.counts["tls_connections"] += 1
                        status, value = api.handle(
                            method, target, body, "connection", request.stem
                        )
                        api.counts["completed"] += 1
                        raw = c.encode(value)
                        write_private(
                            response,
                            (
                                f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\nContent-Length: {len(raw)}\r\n\r\n"
                            ).encode()
                            + raw,
                        )
                        births[request.name] = births[response.name] = checkpoint
                        for effect in inputs.glob("effect-*.json"):
                            births.setdefault(effect.name, checkpoint)
                        responses.append(
                            b2u_response_observation(
                                checkpoint,
                                len(responses) + 1,
                                request,
                                response,
                                inputs
                                / ("effect-" + str(api.counts["effects"]) + ".json"),
                                api.certificate,
                                api.configuration,
                                channels,
                            )
                        )
                    api.drain_window()
                    record["response_observations"] = responses
                    if row.command == "plan":
                        name = "work/" + c.B2U_PLAN_FILES[row.stage]
                        progressive[name] = cache[row.stage][name]
                    elif row.command == "show_plan":
                        name = "capture/" + row.stage + "/show_plan.stdout"
                        progressive[name] = cache[row.stage][name]
                    elif row.command == "apply":
                        if row.stage in ("N", "U"):
                            progressive["work/terraform.tfstate.backup"] = progressive[
                                "work/terraform.tfstate"
                            ]
                        if row.stage != "V":
                            progressive["work/terraform.tfstate"] = c.encode(
                                B2ConfiguredRemovalStateTests().state(
                                    case,
                                    row.stage,
                                    (1, 2, 4, 4)[c.B2U_STAGES.index(row.stage)],
                                )
                            )
                    elif row.command == "show_state":
                        if row.stage == "B":
                            raw = cache["N"]["capture/B/show_state.stdout"]
                        else:
                            plan: Any = c.strict_json(
                                cache[row.stage][
                                    "capture/" + row.stage + "/show_plan.stdout"
                                ]
                            )
                            raw = c.encode(
                                {
                                    "format_version": "1.0",
                                    "terraform_version": c.TF_VERSION,
                                    "values": plan["planned_values"]
                                    if row.stage == "U"
                                    else plan["prior_state"]["values"],
                                }
                            )
                        progressive["capture/" + row.stage + "/show_state.stdout"] = raw
                entries: list[c.JSON] = []
                for path in sorted(inputs.iterdir()):
                    producer, classification = input_role(path.name, case)
                    entries.append(
                        {
                            "path": path.name,
                            "sha256": c.sha256(path.read_bytes()),
                            "type": "file",
                            "bytes": path.stat().st_size,
                            "producer": producer,
                            "checkpoint_id": births.get(path.name),
                            "class": classification,
                        }
                    )
                registry: c.Record = {
                    "schema": "b2u_input_registry_v1",
                    "entries": entries,
                }
                registries[checkpoint] = registry
                if previous_registry is None:
                    previous_registry = registry
                    write_private(
                        evidence / "checkpoints" / (case + "-initial-registry.json"),
                        c.encode(registry),
                    )
                bound = c.mapping(record["input_binding"])
                zero = (inputs / "b2u-configuration-0.json").read_bytes()
                epoch = c.b2u_epoch(checkpoint)
                bound.update(
                    {
                        "regular_inputs_manifest_sha256": c.sha256(
                            c.encode(previous_registry)
                        ),
                        "configuration_sha256": c.sha256(b"null\n" if epoch else zero),
                        "previous_generation_sha256": c.sha256(zero) if epoch else None,
                    }
                )
                previous_registry = registry
                for name, data in progressive.items():
                    original = outputs / name
                    original.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    if original.exists():
                        original.write_bytes(data)
                    else:
                        write_private(original, data)
                    if name == "work/main.tf":
                        continue
                    copied = evidence / "checkpoints" / checkpoint / "outputs" / name
                    copied.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    write_private(copied, data)
                    metadata = Scanner(
                        channels, collect_locations=True, collect_spans=True
                    ).artifact(
                        copied,
                        json_output=copied.name
                        in ("show_plan.stdout", "show_state.stdout"),
                    )
                    c.sequence(record["artifacts"]).append(
                        {
                            **metadata,
                            "original_path": case + "/outputs/" + name,
                            "copy_path": copied.relative_to(evidence).as_posix(),
                            "copy_sha256": c.sha256(data),
                            "mirror_target": None,
                            "mirror_target_sha256": None,
                        }
                    )
            write_private(
                evidence / case / "result.json",
                c.encode(
                    {
                        "case_id": case,
                        "input_registry": previous_registry,
                        "required_artifacts": [name for name in progressive],
                    }
                ),
            )
            write_private(
                evidence / case / "outer-lifetime.json",
                c.encode(
                    {
                        "all_owned_dead": True,
                        "reap_complete": True,
                        "namespace_identified": True,
                    }
                ),
            )
        model["scale_registries"] = registries
        model["scale_channels"] = channels_by_case

    def test_admitted_unknown_exits_preserve_both_epochs_through_quarantine(
        self,
    ) -> None:
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2U_SUITE_CONTRACT
        )
        flow = B2FinalizationFlowTests()
        for case in c.B2U_CASES:
            for stage in ("N", "V"):
                with self.subTest(case=case, stage=stage):
                    for model in B2PhysicalSettlementTests().physical_model(
                        source_hashes=sources, b2u=True
                    ):
                        flow.prepare_originals(model, hazards=True, scale=False)
                        if case == "B2UH":
                            B2WorkerParentFlowTests().exercise("B2UP", model=model)
                        B2WorkerParentFlowTests().exercise(
                            case, pending_exit=True, pending_stage=stage, model=model
                        )
                        physical = (
                            sum(path.is_file() for path in model["evidence"].rglob("*"))
                            + 6
                        )
                        actual = flow.exercise_finalization(
                            model, expected_physical=physical
                        )
                        for name, digest in model["upstream_original_hashes"].items():
                            self.assertEqual(
                                c.sha256((actual["root"] / name).read_bytes()), digest
                            )
                        result = next(
                            c.mapping(item)
                            for item in c.sequence(actual["summary"]["b2u_results"])
                            if c.mapping(item)["case_id"] == case
                        )
                        stages = [
                            c.mapping(item) for item in c.sequence(result["stages"])
                        ]
                        position = c.B2U_STAGES.index(stage)
                        self.assertEqual(
                            [item["validity"] for item in stages],
                            ["valid"] * position
                            + ["invalid"]
                            + ["not_started"] * (3 - position),
                        )
                        unknown = c.mapping(
                            c.sequence(stages[position]["actual_exits"])[-1]
                        )
                        self.assertEqual(
                            unknown,
                            {
                                "command_id": case + "_" + stage + "_05",
                                "exit": None,
                                "signal": None,
                                "not_started": False,
                            },
                        )
                        self.assertEqual(
                            actual["terminal"]["primary_safe_code"],
                            "unowned_trace_event",
                        )
                        self.assertEqual(
                            actual["terminal"]["finalization_safe_code"],
                            "malformed_json",
                        )
                        self.assertEqual(
                            actual["external"]["unknown_totals"], list(c.BUDGET_FIELDS)
                        )
                        self.assertEqual(
                            (
                                actual["root"]
                                / case
                                / "outputs/capture"
                                / stage
                                / "output.stdout"
                            ).read_bytes(),
                            b"",
                        )
                        self.assertEqual(
                            (
                                actual["root"]
                                / case
                                / "inputs/b2u-configuration-1.json"
                            ).exists(),
                            stage == "V",
                        )
                        if case == "B2UH":
                            self.assertEqual(result["omission"], "fail")
                            self.assertNotEqual(
                                result["admissibility"], "candidate_admissible"
                            )

    def test_pre_admission_stop_preserves_zero_new_commands_and_quarantine(
        self,
    ) -> None:
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2U_SUITE_CONTRACT
        )
        flow = B2FinalizationFlowTests()
        for model in B2PhysicalSettlementTests().physical_model(
            source_hashes=sources, b2u=True
        ):
            flow.prepare_originals(model, hazards=True, scale=False)
            B2WorkerParentFlowTests().exercise(
                "B2UP", pre_admission_stop=True, model=model
            )
            physical = sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
            actual = flow.exercise_finalization(model, expected_physical=physical)
            self.assertEqual(actual["terminal"]["result"], "invalid")
            self.assertEqual(
                actual["terminal"]["primary_safe_code"], "unit_pre_admission"
            )
            self.assertIsNone(actual["terminal"]["finalization_safe_code"])
            self.assertFalse(
                any(item["case_id"] in c.B2U_CASES for item in model["admissions"])
            )
            self.assertEqual(
                [key for key in model["records"] if key.startswith("B2")], ["B2UP0"]
            )
            for result in c.sequence(actual["summary"]["b2u_results"]):
                for stage in c.sequence(c.mapping(result)["stages"]):
                    for command in c.sequence(c.mapping(stage)["actual_exits"]):
                        self.assertIs(c.mapping(command)["not_started"], True)
                        self.assertIsNone(c.mapping(command)["exit"])
                        self.assertIsNone(c.mapping(command)["signal"])
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((actual["root"] / name).read_bytes()), digest)

    def test_terminal_write_and_fsync_faults_preserve_the_primary_negative(
        self,
    ) -> None:
        """Retain a known negative even when terminal durability is uncertain."""
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2U_SUITE_CONTRACT
        )
        flow = B2FinalizationFlowTests()
        for fault in ("write_after", "fsync"):
            with self.subTest(fault=fault):
                for model in B2PhysicalSettlementTests().physical_model(
                    source_hashes=sources, b2u=True
                ):
                    flow.prepare_originals(
                        model, hazards=True, scale=False, modeled_cases=True
                    )
                    B2WorkerParentFlowTests().exercise(
                        "B2UH", output_fault="secret", model=model
                    )
                    physical = (
                        sum(path.is_file() for path in model["evidence"].rglob("*")) + 7
                    )
                    actual = flow.exercise_finalization(
                        model, terminal_failure=fault, expected_physical=physical
                    )
                    self.assertEqual(actual["terminal"]["result"], "invalid")
                    self.assertEqual(
                        actual["terminal"]["primary_safe_code"],
                        "b2u_unexpected_output_secret",
                    )
                    self.assertEqual(
                        actual["terminal"]["finalization_safe_code"],
                        "b2_failure_terminal_incomplete",
                    )
                    self.assertEqual(actual["external"]["status"], "quarantined")
                    self.assertEqual(
                        c.mapping(actual["external"]["completion"])["completion_kind"],
                        "none",
                    )
                    for name, digest in model["upstream_original_hashes"].items():
                        self.assertEqual(
                            c.sha256((actual["root"] / name).read_bytes()), digest
                        )

    def test_complete_output_faults_reach_failure_records_and_quarantine(self) -> None:
        """Preserve complete wrong-output observations through real finalization."""
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2U_SUITE_CONTRACT
        )
        flow = B2FinalizationFlowTests()
        for fault in ("missing_hazard", "unexpected_hazard", "secret"):
            with self.subTest(fault=fault):
                for model in B2PhysicalSettlementTests().physical_model(
                    source_hashes=sources, b2u=True
                ):
                    flow.prepare_originals(
                        model, hazards=True, scale=False, modeled_cases=True
                    )
                    B2WorkerParentFlowTests().exercise(
                        "B2UH", output_fault=fault, model=model
                    )
                    physical = (
                        sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
                    )
                    actual = flow.exercise_finalization(
                        model, expected_physical=physical
                    )
                    for name, digest in model["upstream_original_hashes"].items():
                        self.assertEqual(
                            c.sha256((actual["root"] / name).read_bytes()), digest
                        )
                    result = c.mapping(c.sequence(actual["summary"]["b2u_results"])[1])
                    self.assertEqual(result["proof_result"], "valid_fail")
                    self.assertEqual(result["control_result"], "fail")
                    self.assertEqual(result["omission"], "fail")
                    self.assertEqual(result["admissibility"], "forbidden")
                    stage = c.mapping(c.sequence(result["stages"])[0])
                    commands = [
                        c.mapping(item) for item in c.sequence(stage["actual_exits"])
                    ]
                    executed = 8 if fault == "missing_hazard" else 5
                    self.assertEqual(
                        [item["not_started"] for item in commands],
                        [False] * executed + [True] * (10 - executed),
                    )
                    self.assertTrue(
                        all(
                            item["exit"] is not None and item["signal"] is None
                            for item in commands[:executed]
                        )
                    )
                    self.assertEqual(actual["terminal"]["result"], "valid_fail")
                    self.assertIsNone(actual["terminal"]["finalization_safe_code"])

    def test_partial_update_originals_reach_final_scan_and_quarantine(self) -> None:
        """Carry each durable partial commit through the production failure publisher."""
        import contract as c

        sources = c.source_inventory(
            Path(__file__).resolve().parents[1], c.B2U_SUITE_CONTRACT
        )
        flow = B2FinalizationFlowTests()
        for case in c.B2U_CASES:
            for fault in ("after_nullable", "after_typed"):
                with self.subTest(case=case, fault=fault):
                    for model in B2PhysicalSettlementTests().physical_model(
                        source_hashes=sources, b2u=True
                    ):
                        flow.prepare_originals(model, hazards=True, scale=False)
                        if case == "B2UH":
                            B2WorkerParentFlowTests().exercise("B2UP", model=model)
                        B2WorkerParentFlowTests().exercise(
                            case, update_fault=fault, model=model
                        )
                        physical = (
                            sum(path.is_file() for path in model["evidence"].rglob("*"))
                            + 6
                        )
                        actual = flow.exercise_finalization(
                            model, expected_physical=physical
                        )
                        for name, digest in model["upstream_original_hashes"].items():
                            self.assertEqual(
                                c.sha256((actual["root"] / name).read_bytes()), digest
                            )
                        result = next(
                            c.mapping(item)
                            for item in c.sequence(actual["summary"]["b2u_results"])
                            if c.mapping(item)["case_id"] == case
                        )
                        stages = [
                            c.mapping(item) for item in c.sequence(result["stages"])
                        ]
                        update = stages[2]
                        revision = 2 if fault == "after_nullable" else 3
                        self.assertEqual(
                            c.mapping(update["observed_counts"])["effects"],
                            revision - 1,
                        )
                        self.assertEqual(
                            c.mapping(update["observed_counts"])["received"], revision
                        )
                        exits = [
                            c.mapping(item)
                            for item in c.sequence(update["actual_exits"])
                        ]
                        self.assertEqual(
                            [item["exit"] for item in exits], [2, 0, 7, None, None]
                        )
                        self.assertEqual(
                            [item["not_started"] for item in exits],
                            [False, False, False, True, True],
                        )
                        self.assertTrue(
                            all(
                                c.mapping(item)["not_started"]
                                for item in c.sequence(stages[3]["actual_exits"])
                            )
                        )
                        self.assertEqual(
                            actual["terminal"]["primary_safe_code"], "b2_command_exit"
                        )
                        self.assertIsNone(actual["terminal"]["finalization_safe_code"])

    def test_partial_update_worker_parent_seals_preserve_each_committed_prefix(
        self,
    ) -> None:
        """Require exact interrupted wire, effect, state and finding originals."""
        import contract as c

        for case in c.B2U_CASES:
            for fault in ("after_nullable", "after_typed"):
                with self.subTest(case=case, fault=fault):
                    B2WorkerParentFlowTests().exercise(case, update_fault=fault)

    def test_both_configured_removal_worker_parent_chains(self) -> None:
        """Retain the two complete worker chains alongside interrupted controls."""
        import contract as c

        for case in c.B2U_CASES:
            with self.subTest(case=case):
                B2WorkerParentFlowTests().exercise(case)

    def test_shared_physical_model_keeps_new_graph_and_measured_totals(self) -> None:
        import contract as c

        for model in B2PhysicalSettlementTests().physical_model(b2u=True):
            self.assertIs(model["suite"], c.B2U_SUITE_CONTRACT)
            self.assertEqual(len(model["admissions"]), 130)
            self.assertEqual(
                list(model["records"]), list(c.B2U_SUITE_CONTRACT.checkpoint_ids)
            )
            self.assertEqual(
                sum(len(row["producer_windows"]) for row in model["records"].values()),
                452,
            )
            self.assertEqual(
                (model["observed"]["received"], model["observed"]["effects"]), (56, 17)
            )
            c.validate_b2u_record_sizes(model["run"], model["summary"])
            self.assertEqual(model["current"]["status"], "in_flight")

    def test_actual_new_parent_record_builder(self) -> None:
        B2RunnerAssemblyTests().test_real_parent_record_builder_accepts_one_complete_fixed_graph(
            b2u=True
        )

    def test_full_scale_configured_removal_retains_1200_negative_rows_and_all_exits(
        self,
    ) -> None:
        import contract as c

        flow = B2FinalizationFlowTests()
        for model in B2PhysicalSettlementTests().physical_model(b2u=True):
            flow.prepare_originals(model, hazards=True, finalization_failure=True)
            artifacts = [
                c.mapping(item)
                for record in model["records"].values()
                for item in c.sequence(record["artifacts"])
                if c.mapping(item)["format"] != "directory"
            ]
            self.assertEqual(len(artifacts), 9500)
            matched = 0
            cutoffs: list[int] = []
            for index, artifact in enumerate(artifacts):
                if 9500 - index + matched == 1200:
                    cutoffs.append(index + 1)
                matched += artifact["check"] == "match"
            self.assertTrue(cutoffs)
            actual = flow.exercise_finalization(model, scan_failure_after=cutoffs[0])
            retained = actual["retained_snapshots"]
            self.assertEqual(len(retained), 1200)
            self.assertLess(len({row["sha256"] for row in retained}), 1200)
            self.assertTrue(
                all(
                    row["check"] == "match" or row["completeness"] == "incomplete"
                    for row in retained
                )
            )
            self.assertEqual(actual["run"]["primary_safe_code"], None)
            self.assertEqual(actual["run"]["finalization_safe_code"], "unit_final_scan")
            for result in c.sequence(actual["summary"]["b2u_results"]):
                stages = [
                    c.mapping(stage)
                    for stage in c.sequence(c.mapping(result)["stages"])
                ]
                commands = [
                    c.mapping(command)
                    for stage in stages
                    for command in c.sequence(stage["actual_exits"])
                ]
                self.assertEqual(len(commands), 25)
                for stage in stages:
                    self.assertEqual(stage["actual_exits"], stage["expected_exits"])
                self.assertTrue(
                    all(
                        command["not_started"] is False
                        and command["exit"] is not None
                        and command["signal"] is None
                        for command in commands
                    )
                )
            self.assertLessEqual(
                len(c.sequence(actual["summary"]["artifact_metadata"])), 4000
            )
            self.assertLessEqual(actual["sizes"]["nonartifact_nodes"], 20000)
            self.assertLessEqual(actual["sizes"]["combined_nodes"], 88000)

    def test_configured_removal_decode_failures_retain_observed_matches(self) -> None:
        import contract as c

        flow = B2FinalizationFlowTests()
        for variant in ("malformed", "trailing", "escaped", "foreign"):
            with self.subTest(variant=variant):
                for model in B2PhysicalSettlementTests().physical_model(b2u=True):
                    flow.prepare_originals(
                        model, hazards=True, scale=False, modeled_cases=True
                    )
                    physical = (
                        sum(path.is_file() for path in model["evidence"].rglob("*")) + 6
                    )
                    actual = flow.exercise_finalization(
                        model,
                        decode_failure=True,
                        decode_variant=variant,
                        expected_physical=physical,
                    )
                    failure = actual["failure"]
                    self.assertIsNone(failure["primary_safe_code"])
                    self.assertEqual(
                        failure["finalization_safe_code"], "malformed_json"
                    )
                    channel = "B2UP_T" if variant == "foreign" else "G"
                    known_channel = channel if variant == "foreign" else "B2UH_G"
                    self.assertEqual(failure["known_leak_channels"], [known_channel])
                    manifests = c.sequence(failure["retained_scan_findings"])
                    self.assertEqual(len(manifests), 1)
                    retained = c.validate_b2u_finding_manifest(manifests[0])
                    self.assertEqual(retained["checkpoint_id"], "B2UH_V_05")
                    self.assertEqual(retained["source_hashes"], model["sources"])
                    self.assertEqual(
                        retained["originals_manifest_sha256"],
                        model["manifests"]["B2UH_V_05"],
                    )
                    self.assertIs(retained["complete"], False)
                    findings = [
                        c.validate_b2u_finding(item)
                        for item in c.sequence(retained["findings"])
                    ]
                    self.assertTrue(findings)
                    for finding in findings:
                        self.assertEqual(finding["channel"], channel)
                        self.assertEqual(
                            finding["artifact_ref"],
                            "checkpoints/B2UH_V_05/outputs/work/terraform.tfstate",
                        )
                        self.assertEqual(
                            finding["artifact_sha256"], c.sha256(actual["decode_raw"])
                        )
                        self.assertIs(finding["expected"], False)
                        self.assertEqual(finding["disposition"], "forbidden_secret")
                        self.assertEqual(finding["origin"], "unexpected")
                        self.assertIsNone(finding["origin_ref"])
                        self.assertGreater(
                            c.integer(finding["occurrence_end"]),
                            c.integer(finding["occurrence_start"]),
                        )

    def test_configured_removal_source_plan_epoch_tampering_reaches_quarantine(
        self,
    ) -> None:
        for tamper in ("source", "plan", "epoch"):
            with self.subTest(tamper=tamper):
                B2FinalizationFlowTests().exercise_envelope_failure(
                    "hash",
                    scale=False,
                    configured_removal=True,
                    tamper=tamper,
                )

    def test_configured_removal_whole_envelope_failures_quarantine(self) -> None:
        modes = ("hash", "missing", "duplicate", "overlap", "deadline", "settlement")
        for mode in modes:
            with self.subTest(mode=mode):
                B2FinalizationFlowTests().exercise_envelope_failure(
                    mode,
                    scale=False,
                    configured_removal=True,
                )

    def test_bounded_configured_removal_model_reaches_durable_settlement(self) -> None:
        flow = B2FinalizationFlowTests()
        for model in B2PhysicalSettlementTests().physical_model(b2u=True):
            flow.prepare_originals(model, hazards=True, scale=False, modeled_cases=True)
            physical = sum(path.is_file() for path in model["evidence"].rglob("*")) + 5
            actual = flow.exercise_finalization(model, expected_physical=physical)
            self.assertEqual(actual["run"]["proof_completion"], "complete")
            self.assertEqual(len(model["records"]), 113)
            self.assertEqual(
                sum(
                    len(record["producer_windows"])
                    for record in model["records"].values()
                ),
                452,
            )
            self.assertEqual(len(model["admissions"]), 130)

    def test_full_scale_configured_removal_uses_real_final_scan_and_settlement(
        self,
    ) -> None:
        """Validate all 12,000 files through production finalization."""
        import contract as c

        flow = B2FinalizationFlowTests()
        for model in B2PhysicalSettlementTests().physical_model(b2u=True):
            flow.prepare_originals(model, hazards=True)
            counts = [
                sum(
                    c.mapping(item)["format"] != "directory"
                    for item in c.sequence(record["artifacts"])
                )
                for record in model["records"].values()
            ]
            self.assertEqual(counts, [85] * 8 + [84] * 105)
            self.assertEqual(sum(counts), 9500)
            actual = flow.exercise_finalization(model)
            self.assertEqual(
                sum(path.is_file() for path in actual["root"].rglob("*")), 12000
            )
            self.assertEqual(len(c.sequence(actual["summary"]["b2u_results"])), 2)
            self.assertEqual(actual["run"]["proof_completion"], "complete")
            self.assertEqual(
                actual["run"]["operation_admissibility"], "exclusions_required"
            )
            self.assertLessEqual(
                len(c.sequence(actual["summary"]["artifact_metadata"])), 4000
            )
            self.assertLessEqual(actual["sizes"]["nonartifact_nodes"], 20000)
            self.assertLessEqual(actual["sizes"]["combined_nodes"], 88000)

    def test_both_new_worker_originals_reach_final_scan_and_durable_settlement(
        self,
    ) -> None:
        import contract as c

        source = Path(__file__).resolve().parents[1]
        sources = c.source_inventory(source, c.B2U_SUITE_CONTRACT)
        flow = B2FinalizationFlowTests()
        for model in B2PhysicalSettlementTests().physical_model(
            source_hashes=sources, b2u=True
        ):
            flow.prepare_originals(model, hazards=True, scale=False)
            for case in c.B2U_CASES:
                B2WorkerParentFlowTests().exercise(case, model=model)
            physical = sum(path.is_file() for path in model["evidence"].rglob("*")) + 5
            self.assertLessEqual(physical, 12000)
            result = flow.exercise_finalization(model, expected_physical=physical)
            for name, digest in model["upstream_original_hashes"].items():
                self.assertEqual(c.sha256((result["root"] / name).read_bytes()), digest)
            self.assertEqual(result["run"]["proof_completion"], "complete")
            self.assertEqual(
                result["run"]["operation_admissibility"], "exclusions_required"
            )
            self.assertEqual(len(c.sequence(result["summary"]["b2u_results"])), 2)

    def evidence(
        self,
        case: str,
        last: str | None = None,
    ) -> tuple[
        dict[str, contract.Record], list[contract.JSON], dict[str, contract.Record]
    ]:
        import contract as c

        names = [
            name
            for name in c.B2U_CHECKPOINT_IDS
            if c.B2U_CHECKPOINT_CASES[name] == case
        ]
        if last is not None:
            names = names[: names.index(last) + 1]
        records = {
            name: B2ConfiguredRemovalCheckpointTests().checkpoint(name)
            for name in names
        }
        admissions: list[c.JSON] = [
            {
                "case_id": case,
                "checkpoint_id": row.checkpoint,
                "actual_exit": c.b2_expected_exit(row),
            }
            for row in c.B2U_COMMANDS
            if row.case_id == case and row.checkpoint in records
        ]
        references = {
            c.string(c.mapping(item)["checkpoint_id"]): c.mapping(item)
            for stage in B2ConfiguredRemovalResultTests().stages(case)
            for item in c.sequence(c.mapping(stage)["checkpoint_refs"])
            if c.mapping(item)["checkpoint_id"] in records
        }
        return records, admissions, references

    def test_case_builder_preserves_complete_graph_and_all_unknown_exit_boundaries(
        self,
    ) -> None:
        import contract as c
        from run_proof import b2_case_result

        for case in c.B2U_CASES:
            records, admissions, references = self.evidence(case)
            complete = b2_case_result(
                case,
                records,
                admissions,
                references,
                namespace_started=True,
                verified=True,
                b2u=True,
            )
            self.assertEqual(c.mapping(complete["observed_counts"])["received"], 8)
            self.assertEqual(c.mapping(complete["observed_counts"])["effects"], 3)
            self.assertEqual(
                complete["control_result"],
                "pass" if case == "B2UH" else "not_applicable",
            )
            with self.assertRaises(c.Invalid):
                b2_case_result(
                    case,
                    records,
                    admissions,
                    references,
                    namespace_started=True,
                    verified=True,
                )
            names = [
                name
                for name in c.B2U_CHECKPOINT_IDS
                if c.B2U_CHECKPOINT_CASES[name] == case
            ]
            for row in (row for row in c.B2U_COMMANDS if row.case_id == case):
                with self.subTest(checkpoint=row.checkpoint):
                    prefix, admitted, refs = self.evidence(
                        case, names[names.index(row.checkpoint) - 1]
                    )
                    admitted.append(
                        {
                            "case_id": case,
                            "checkpoint_id": row.checkpoint,
                            "actual_exit": None,
                        }
                    )
                    stopped = b2_case_result(
                        case,
                        prefix,
                        admitted,
                        refs,
                        namespace_started=True,
                        verified=False,
                        primary_safe_code="unit_unobserved_exit",
                        b2u=True,
                    )
                    self.assertEqual(stopped["proof_result"], "invalid")
                    stage = c.mapping(
                        c.sequence(stopped["stages"])[c.B2U_STAGES.index(row.stage)]
                    )
                    observed = next(
                        c.mapping(item)
                        for item in c.sequence(stage["actual_exits"])
                        if c.mapping(item)["command_id"] == row.checkpoint
                    )
                    self.assertEqual(
                        observed,
                        {
                            "command_id": row.checkpoint,
                            "exit": None,
                            "signal": None,
                            "not_started": False,
                        },
                    )
                    self.assertEqual(stage["primary_safe_code"], "unit_unobserved_exit")
                    self.assertEqual(
                        stage["admissibility"],
                        "forbidden" if case == "B2UH" else "blocked",
                    )

    def test_case_builder_late_scan_failure_keeps_all_25_exits_and_seals(self) -> None:
        import contract as c
        from run_proof import b2_case_result

        for case in c.B2U_CASES:
            records, admissions, references = self.evidence(case)
            for reference in references.values():
                reference["complete"] = False
            result = b2_case_result(
                case,
                records,
                admissions,
                references,
                namespace_started=True,
                verified=False,
                finalization_safe_code="unit_final_scan_failure",
                b2u=True,
            )
            self.assertEqual(result["proof_result"], "invalid")
            self.assertIsNone(result["primary_safe_code"])
            self.assertEqual(
                result["finalization_safe_code"], "unit_final_scan_failure"
            )
            stages = [c.mapping(item) for item in c.sequence(result["stages"])]
            self.assertTrue(all(stage["validity"] == "invalid" for stage in stages))
            actual = [
                item for stage in stages for item in c.sequence(stage["actual_exits"])
            ]
            self.assertEqual(len(actual), 25)
            self.assertTrue(
                all(c.mapping(item)["not_started"] is False for item in actual)
            )
            self.assertEqual(
                actual,
                [
                    c.b2_expected_exit(row)
                    for row in c.B2U_COMMANDS
                    if row.case_id == case
                ],
            )

    def test_parent_generation_requires_exact_retained_n05_and_predecessor_hash(
        self,
    ) -> None:
        import copy

        import contract as c
        from run_proof import b2u_bound_generation
        from synthetic_api import b2u_configuration

        for case in c.B2U_CASES:
            channels = {
                name: "gmi_" + name + "_" + str(index + 1) * 48
                for index, name in enumerate(c.b2u_channel_roles(case))
            }
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                inputs = root / case / "inputs"
                inputs.mkdir(parents=True, mode=0o700)
                original = c.encode(b2u_configuration(case, "public-ca", channels))
                path0 = inputs / "b2u-configuration-0.json"
                path0.write_bytes(original)
                path0.chmod(0o600)
                predecessor = case + "_N_05"
                manifest = B2ConfiguredRemovalCheckpointTests().checkpoint(predecessor)
                binding0 = c.mapping(manifest["input_binding"])
                binding0["configuration_sha256"] = c.sha256(original)
                self.assertEqual(
                    b2u_bound_generation(
                        inputs, case + "_B_01", binding0, "public-ca", channels, {}, {}
                    ),
                    original,
                )
                path1 = inputs / "b2u-configuration-1.json"
                path1.write_bytes(b"null\n")
                path1.chmod(0o600)
                binding1 = copy.deepcopy(
                    c.mapping(
                        B2ConfiguredRemovalCheckpointTests().checkpoint(case + "_U_01")[
                            "input_binding"
                        ]
                    )
                )
                binding1["previous_generation_sha256"] = c.sha256(original)
                binding1["configuration_sha256"] = c.sha256(b"null\n")
                with self.assertRaises(c.Invalid):
                    b2u_bound_generation(
                        inputs, case + "_U_01", binding1, "public-ca", channels, {}, {}
                    )
                destination = root / "checkpoints" / predecessor / "manifest.json"
                destination.parent.mkdir(parents=True, mode=0o700)
                encoded = c.encode(c.validate_b2u_checkpoint(manifest))
                destination.write_bytes(encoded)
                destination.chmod(0o600)
                records = {predecessor: manifest}
                hashes: c.Record = {predecessor: c.sha256(encoded)}
                for checkpoint, owner in c.B2U_CHECKPOINT_CASES.items():
                    if owner == case and c.b2u_epoch(checkpoint) == 1:
                        self.assertEqual(
                            b2u_bound_generation(
                                inputs,
                                checkpoint,
                                binding1,
                                "public-ca",
                                channels,
                                records,
                                hashes,
                            ),
                            b"null\n",
                        )
                with self.assertRaises(c.Invalid):
                    b2u_bound_generation(
                        inputs,
                        case + "_N_05",
                        binding0,
                        "public-ca",
                        channels,
                        records,
                        hashes,
                    )
                for field, wrong in (
                    ("previous_generation_sha256", "8" * 64),
                    ("configuration_sha256", c.sha256(original)),
                    ("input_epoch", 0),
                ):
                    with self.subTest(field=field), self.assertRaises(c.Invalid):
                        b2u_bound_generation(
                            inputs,
                            case + "_U_01",
                            {**binding1, field: wrong},
                            "public-ca",
                            channels,
                            records,
                            hashes,
                        )
                destination.write_bytes(encoded + b" ")
                with self.assertRaises(c.Invalid):
                    b2u_bound_generation(
                        inputs,
                        case + "_U_01",
                        binding1,
                        "public-ca",
                        channels,
                        records,
                        hashes,
                    )
                destination.write_bytes(encoded)
                mismatched = copy.deepcopy(manifest)
                mismatched["sealed"] = False
                with self.assertRaises(c.Invalid):
                    b2u_bound_generation(
                        inputs,
                        case + "_U_01",
                        binding1,
                        "public-ca",
                        channels,
                        {predecessor: mismatched},
                        hashes,
                    )


class B2ConfiguredRemovalIsolationTests(unittest.TestCase):
    """Bind selectors, immutable generations and compatibility environments."""

    def test_generation_reader_rejects_early_stale_or_unowned_originals(self) -> None:
        import contract as c
        from synthetic_api import b2u_configuration
        from worker import b2u_generation

        for case in c.B2U_CASES:
            channels = {
                name: "gmi_" + name + "_" + str(index + 1) * 48
                for index, name in enumerate(c.b2u_channel_roles(case))
            }
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                first = root / "b2u-configuration-0.json"
                second = root / "b2u-configuration-1.json"
                original = c.encode(b2u_configuration(case, "public-ca", channels))
                first.write_bytes(original)
                first.chmod(0o600)
                for checkpoint, owner in c.B2U_CHECKPOINT_CASES.items():
                    if owner == case and c.b2u_epoch(checkpoint) == 0:
                        self.assertEqual(
                            b2u_generation(root, checkpoint, "public-ca", channels),
                            (original, None),
                        )
                with self.assertRaises(OSError):
                    b2u_generation(root, case + "_U_01", "public-ca", channels)
                second.write_bytes(b"null\n")
                second.chmod(0o600)
                for checkpoint, owner in c.B2U_CHECKPOINT_CASES.items():
                    if owner != case:
                        continue
                    if c.b2u_epoch(checkpoint) == 0:
                        with self.assertRaises(c.Invalid):
                            b2u_generation(root, checkpoint, "public-ca", channels)
                    else:
                        self.assertEqual(
                            b2u_generation(root, checkpoint, "public-ca", channels),
                            (b"null\n", c.sha256(original)),
                        )
                for wrong in (b"null", b"{}\n", original):
                    second.write_bytes(wrong)
                    with self.assertRaises(c.Invalid):
                        b2u_generation(root, case + "_U_01", "public-ca", channels)
                second.write_bytes(b"null\n")
                first.write_bytes(c.encode({"cert": "changed"}))
                with self.assertRaises(c.Invalid):
                    b2u_generation(root, case + "_V_05", "public-ca", channels)
                first.write_bytes(original)
                first.chmod(0o640)
                with self.assertRaises(c.Invalid):
                    b2u_generation(root, case + "_U_01", "public-ca", channels)
                first.chmod(0o600)
                alias = root / "first-alias"
                os.link(first, alias)
                with self.assertRaises(c.Invalid):
                    b2u_generation(root, case + "_U_01", "public-ca", channels)
                alias.unlink()
                second.unlink()
                second.symlink_to(first.name)
                with self.assertRaises(OSError):
                    b2u_generation(root, case + "_U_01", "public-ca", channels)

    def test_all_50_environments_bind_only_the_source_selected_epoch(self) -> None:
        import contract as c
        from synthetic_api import b2u_configuration
        from worker import b2_environment, b2u_environment

        channels = {
            name: "gmi_" + name + "_" + str(index + 1) * 48
            for index, name in enumerate(("T", "G", "HE"))
        }
        old = b2_environment(
            "B2C", 12345, "public-ca", {name: channels[name] for name in ("T", "G")}
        )
        for row in c.B2U_COMMANDS:
            own = {name: channels[name] for name in c.b2u_channel_roles(row.case_id)}
            with self.subTest(checkpoint=row.checkpoint):
                value = b2u_environment(row.checkpoint, 12345, "public-ca", own)
                self.assertEqual(len(value), 14)
                self.assertEqual(set(value), set(old))
                for key in old:
                    if key != "TF_VAR_b2_encryption_config":
                        self.assertEqual(value[key], old[key])
                expected = (
                    b2u_configuration(row.case_id, "public-ca", own)
                    if c.b2u_epoch(row.checkpoint) == 0
                    else None
                )
                self.assertEqual(
                    value["TF_VAR_b2_encryption_config"],
                    c.encode(expected).decode("ascii").removesuffix("\n"),
                )
                with self.assertRaises(c.Invalid):
                    b2u_environment(
                        row.checkpoint,
                        12345,
                        "public-ca",
                        {**own, "undeclared": "unit"},
                    )
                with self.assertRaises(c.Invalid):
                    b2_environment(row.case_id, 12345, "public-ca", own)
        for checkpoint in ("B2U_U_01", "B2UP_R_01", "B2C_N_01", "B2UP0"):
            with self.subTest(checkpoint=checkpoint), self.assertRaises(c.Invalid):
                b2u_environment(checkpoint, 12345, "public-ca", channels)

    def test_exact_new_private_packets_and_old_profile_rejection(self) -> None:
        import contract as c

        hashes: c.Record = {name: "0" * 64 for name in c.B2_SOURCES}
        for case in c.B2U_CASES:
            packet: c.Record = {
                "case_id": case,
                "run_id": "unit-b2u",
                "mode": "case",
                "source_hashes": hashes,
                "peer_port": None,
                "fault": None,
                "command_id": None,
                "suite": c.B2U_SUITE,
                "evidence_profile": c.B2U_PROFILE,
                "checkpoint_id": None,
                "stage_id": None,
                "b2u_selector": c.b2u_selector(case),
            }
            self.assertIs(c.packet_suite(packet), c.B2U_SUITE_CONTRACT)
            for row in c.B2U_COMMANDS:
                if row.case_id != case:
                    continue
                current = {
                    **packet,
                    "mode": "engine",
                    "command_id": row.command,
                    "checkpoint_id": row.checkpoint,
                    "stage_id": row.stage,
                }
                self.assertIs(c.packet_suite(current), c.B2U_SUITE_CONTRACT)
                for field, wrong in (
                    ("stage_id", "R"),
                    ("checkpoint_id", "B2U_" + row.stage + "_01"),
                    ("case_id", "B2UH" if case == "B2UP" else "B2UP"),
                    ("input_epoch", c.b2u_epoch(row.checkpoint)),
                    ("b2_selector", c.b2_selector("B2H")),
                ):
                    with self.subTest(field=field), self.assertRaises(c.Invalid):
                        c.packet_suite({**current, field: wrong})
            for old in (
                c.LEGACY_CONTRACT,
                c.LIFECYCLE_SUITE_CONTRACT,
                c.C5_SUITE_CONTRACT,
                c.B2_SUITE_CONTRACT,
            ):
                with self.subTest(old=old.suite), self.assertRaises(c.Invalid):
                    c.packet_suite(
                        {**packet, "suite": old.suite, "evidence_profile": old.profile}
                    )
            for field in packet:
                missing = dict(packet)
                del missing[field]
                with self.subTest(missing=field), self.assertRaises(c.Invalid):
                    c.packet_suite(missing)
        for case in ("Q1", "LC", "C5C"):
            compatibility: c.Record = {
                "case_id": case,
                "run_id": "unit-b2u",
                "mode": "case",
                "source_hashes": hashes,
                "peer_port": None,
                "fault": None,
                "command_id": None,
                "suite": c.B2U_SUITE,
                "evidence_profile": c.B2U_PROFILE,
                "checkpoint_id": None,
                "stage_id": None,
                "variant": "nonempty" if case == "C5C" else "not_applicable",
            }
            self.assertIs(c.packet_suite(compatibility), c.B2U_SUITE_CONTRACT)
        with self.assertRaises(c.Invalid):
            c.packet_suite({**compatibility, "case_id": "C5M", "variant": "missing"})

    def test_full_checkpoint_journals_and_closed_input_roles(self) -> None:
        from unittest.mock import patch

        import contract as c
        import isolation as iso

        with tempfile.TemporaryDirectory() as folder:
            for case in c.B2U_CASES:
                journal = iso.Journal(
                    Path(folder) / (case + ".jsonl"),
                    "unit-b2u",
                    case,
                    "server",
                    "family",
                    None,
                    None,
                    suite=c.B2U_SUITE_CONTRACT,
                )
                journal.ready()
                for row in c.B2U_COMMANDS:
                    if row.case_id == case:
                        journal.ready(row.command, row.checkpoint)
                prefix = journal.frozen_prefix()
                values = iso.reconcile_journal(
                    journal.path.read_bytes(), c.B2U_SUITE_CONTRACT, prefix=True
                )
                self.assertEqual(prefix["produced"], len(values))
                self.assertEqual(len(values), 26)
                for value in values:
                    self.assertEqual(
                        value["b2_classification"],
                        c.b2u_selector(case)["classification"],
                    )
                    with self.assertRaises(c.Invalid):
                        c.validate_event(value, c.B2_SUITE_CONTRACT)
                journal.seal()
                for name in ("ca.pem", "server.pem"):
                    self.assertEqual(
                        iso.input_role(name, case), ("server", "public_material")
                    )
                for index in range(1, 9):
                    for kind in ("request", "response"):
                        self.assertEqual(
                            iso.input_role(f"{kind}-{index}.http", case),
                            ("server", "wire_effect_custody"),
                        )
                for index in (1, 2, 3):
                    self.assertEqual(
                        iso.input_role(f"effect-{index}.json", case),
                        ("server", "wire_effect_custody"),
                    )
                self.assertEqual(
                    iso.input_role("b2u-configuration-0.json", case),
                    (
                        "worker",
                        "hazardous_configuration"
                        if case == "B2UH"
                        else "public_material",
                    ),
                )
                self.assertEqual(
                    iso.input_role("b2u-configuration-1.json", case),
                    ("worker", "helper"),
                )
                checkpoints = [
                    name
                    for name, owner in c.B2U_CHECKPOINT_CASES.items()
                    if owner == case
                ]
                with (
                    patch.object(iso, "_INPUT_SUITE", c.B2U_SUITE_CONTRACT),
                    patch.object(iso, "_INPUT_CASE", case),
                    patch.object(iso, "_INPUT_CHECKPOINT", None),
                    patch.object(iso, "_INPUT_RECORDS", {}),
                    patch.object(iso, "_DECLARED_INPUTS", {}),
                ):
                    self.assertEqual(
                        iso.declared_registry(),
                        {"schema": "b2u_input_registry_v1", "entries": []},
                    )
                    for checkpoint in checkpoints:
                        iso.input_checkpoint(checkpoint)
                        self.assertEqual(
                            iso.input_role(
                                "checkpoints/" + checkpoint + "/input-binding.json",
                                case,
                            ),
                            ("worker", "helper"),
                        )
                    with self.assertRaises(c.Invalid):
                        iso.input_checkpoint(checkpoints[-1])
                for wrong in (
                    "effect-4.json",
                    "response-9.http",
                    "request-01.http",
                    "b2-configuration.json",
                    "b2u-configuration-2.json",
                    "checkpoints/B2U0/input-binding.json",
                    "unknown.pem",
                ):
                    with self.subTest(path=wrong), self.assertRaises(c.Invalid):
                        iso.input_role(wrong, case)


class B2ConfiguredRemovalAPITests(unittest.TestCase):
    # These doubles exercise private originals without sockets or native admission.
    def fixture(
        self,
        root: Path,
        case: str,
        *,
        channels: dict[str, str] | None = None,
        certificate: str = "unit-public-server",
        ca_certificate: str = "unit-public-ca",
    ) -> object:
        import contract as c
        from isolation import write_private
        from synthetic_api import B2API, b2u_configuration

        api = B2API.__new__(B2API)
        api.__dict__.update(LifecycleAPITests().fixture(root).__dict__)
        api.journal.case_id = case
        api.journal.suite = c.B2U_SUITE_CONTRACT
        api.canaries = (
            channels
            if channels is not None
            else {
                label: "gmi_" + label + "_" + str(index) * 48
                for index, label in enumerate(c.b2u_channel_roles(case), 1)
            }
        )
        api.certificate = certificate
        api.ca_certificate = ca_certificate
        api.configuration = b2u_configuration(case, api.ca_certificate, api.canaries)
        api.response_observations = []
        api._b2u_publication_failed = False
        api.http_limit = 18
        api.tls_limit = 14
        write_private(root / "b2u-configuration-0.json", c.encode(api.configuration))
        return api

    def requests(self, value: object) -> Iterator[tuple[str, str, bytes, str]]:
        import contract as c
        from isolation import write_private
        from synthetic_api import (
            B2API,
            CLIENT_PATH,
            b2_create_request,
            b2u_typed_request,
        )

        api = cast(B2API, value)
        for row in c.B2U_COMMANDS:
            if row.case_id != api.journal.case_id:
                continue
            api.open_window(row.checkpoint)
            api.journal.checkpoint = row.checkpoint
            for step in c.B2U_WINDOWS.get(row.checkpoint, ()):
                method = (
                    "POST" if step == "CREATE" else "GET" if step == "FULL" else "PATCH"
                )
                target = "/api/v2/clients" if step == "CREATE" else CLIENT_PATH
                body = (
                    c.encode(b2_create_request(api.configuration))
                    if step == "CREATE"
                    else c.encode({"encryption_key": None})
                    if step == "NULLABLE"
                    else c.encode(b2u_typed_request())
                    if step == "TYPED"
                    else b""
                )
                yield method, target, body, "request-" + str(api.step + 1)
            api.drain_window()
            if row.stage == "N" and row.index == 5:
                write_private(api.inputs / "b2u-configuration-1.json", b"null\n")

    def test_fifty_windows_six_durable_receipts_and_unchanged_typed_domain(
        self,
    ) -> None:
        import stat
        from unittest.mock import patch

        import contract as c
        from synthetic_api import B2API, b2u_response

        totals = [0, 0]
        for case in c.B2U_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                api = cast(B2API, self.fixture(root, case))
                original_configuration = (
                    root / "b2u-configuration-0.json"
                ).read_bytes()
                syncs: list[str] = []
                real_sync = os.fsync

                def sync(
                    fd: int,
                    real_sync: Callable[[int], None] = real_sync,
                    syncs: list[str] = syncs,
                ) -> None:
                    real_sync(fd)
                    syncs.append(
                        "directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"
                    )

                def event(
                    kind: str,
                    syncs: list[str] = syncs,
                    api: B2API = api,
                    root: Path = root,
                    **_details: object,
                ) -> None:
                    if kind == "effect_committed":
                        self.assertEqual(syncs[-2:], ["file", "directory"])
                        revision = api.counts["effects"]
                        receipt = c.validate_b2u_effect(
                            c.strict_json(
                                (
                                    root / ("effect-" + str(revision) + ".json")
                                ).read_bytes()
                            )
                        )
                        self.assertEqual(
                            api.binding()["state_sha256"], receipt["after_sha256"]
                        )

                cast(MagicMock, api.journal.event).side_effect = event
                with patch.object(os, "fsync", sync):
                    for method, target, body, request in self.requests(api):
                        before = api.binding()
                        with self.assertRaises(c.Invalid):
                            api.handle(
                                method,
                                target + "?fields=client_id",
                                body,
                                "connection",
                                request,
                            )
                        self.assertEqual(api.binding(), before)
                        api.counts["received"] += 1
                        status, response = api.handle(
                            method, target, body, "connection", request
                        )
                        self.assertEqual(status, 201 if api.step == 1 else 200)
                        self.assertEqual(
                            response,
                            b2u_response(
                                api.counts["effects"], api.certificate, api.canaries
                            ),
                        )
                        self.assertEqual(len(response), 19)
                        api.counts["completed"] += 1
                        self.assertEqual(
                            (root / "b2u-configuration-0.json").read_bytes(),
                            original_configuration,
                        )
                self.assertEqual(api.next_command, 25)
                self.assertEqual((api.step, api.counts["effects"]), (8, 3))
                receipts = [
                    c.validate_b2u_effect(
                        c.strict_json((root / f"effect-{index}.json").read_bytes())
                    )
                    for index in (1, 2, 3)
                ]
                self.assertEqual(receipts[1]["after"], receipts[2]["after"])
                self.assertEqual(
                    receipts[2]["before_sha256"], receipts[2]["after_sha256"]
                )
                self.assertEqual(
                    [item["semantic_change"] for item in receipts], [True, True, False]
                )
                self.assertEqual(
                    c.mapping(c.mapping(receipts[2]["after"])["jwt_configuration"]),
                    {"alg": "RS256", "scopes": {}},
                )
                self.assertEqual(
                    api.binding()["effect_refs"], ["effect-1", "effect-2", "effect-3"]
                )
                self.assertIsNone(c.mapping(receipts[2]["after"])["encryption_key"])
                if case == "B2UH":
                    marker = api.canaries["HE"].encode()
                    self.assertIn(marker, (root / "effect-1.json").read_bytes())
                    self.assertNotIn(marker, (root / "effect-2.json").read_bytes())
                    self.assertNotIn(marker, (root / "effect-3.json").read_bytes())
                totals[0] += api.step
                totals[1] += api.counts["effects"]
        self.assertEqual(totals, [16, 6])

    def test_original_response_bindings_reject_wire_receipt_and_epoch_tampering(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import verify_b2u_responses
        from isolation import write_private
        from synthetic_api import B2API

        for case in c.B2U_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                api = cast(B2API, self.fixture(root, case))
                write_private(root / "server.pem", api.certificate.encode())
                write_private(root / "ca.pem", api.ca_certificate.encode())
                for method, target, body, request in self.requests(api):
                    request_raw = (
                        f"{method} {target} HTTP/1.1\r\n"
                        f"Host: 127.0.0.1:12345\r\nAuthorization: Bearer {api.canaries['T']}\r\n"
                        f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
                    ).encode() + body
                    write_private(root / (request + ".http"), request_raw)
                    api.counts["received"] += 1
                    status, response = api.handle(
                        method, target, body, "connection", request
                    )
                    response_body = c.encode(response)
                    response_raw = (
                        f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
                        f"Content-Length: {len(response_body)}\r\n\r\n"
                    ).encode() + response_body
                    path = root / ("response-" + str(api.step) + ".http")
                    write_private(path, response_raw)
                    api.retain_observation(path, request)
                    api.counts["completed"] += 1
                    with self.assertRaises(c.Invalid):
                        api.retain_observation(path, request)
                self.assertEqual(len(api.response_observations), 8)
                for checkpoint in (
                    case + suffix
                    for suffix in ("_B_08", "_N_01", "_U_01", "_U_03", "_V_01")
                ):
                    rows: list[c.JSON] = [
                        item
                        for item in api.response_observations
                        if item["command_id"] == checkpoint
                    ]
                    self.assertEqual(
                        verify_b2u_responses(root, checkpoint, rows, api.canaries), rows
                    )
                    self.assertEqual(
                        verify_b2u_responses(
                            root, checkpoint, rows[:1], api.canaries, complete=False
                        ),
                        rows[:1],
                    )
                    with self.assertRaises(c.Invalid):
                        verify_b2u_responses(root, checkpoint, rows[:-1], api.canaries)
                final_rows: list[c.JSON] = [api.response_observations[-1]]
                for name in (
                    "request-8.http",
                    "response-8.http",
                    "effect-1.json",
                    "effect-2.json",
                    "effect-3.json",
                ):
                    path = root / name
                    original = path.read_bytes()
                    path.write_bytes(original + b" ")
                    with self.assertRaises(c.Invalid):
                        verify_b2u_responses(
                            root, case + "_V_01", final_rows, api.canaries
                        )
                    path.write_bytes(original)
                binding = api.response_observations[-1]
                for key, changed in (
                    ("service_after_sha256", "0" * 64),
                    ("service_revision", 2),
                    ("effect_ref", case + "/inputs/effect-2.json"),
                    ("request_index", 7),
                ):
                    with self.subTest(field=key), self.assertRaises(c.Invalid):
                        verify_b2u_responses(
                            root,
                            case + "_V_01",
                            [{**binding, key: changed}],
                            api.canaries,
                        )

    def test_each_file_or_directory_sync_failure_blocks_later_admission(self) -> None:
        # Failure before publication never proves that the next effect was absent.
        import stat
        from unittest.mock import patch

        import contract as c
        from synthetic_api import B2API

        for target_revision in (1, 2, 3):
            for target_kind in ("file", "directory"):
                with (
                    self.subTest(revision=target_revision, kind=target_kind),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    api = cast(B2API, self.fixture(root, "B2UH"))
                    for method, target, body, request in self.requests(api):
                        next_revision = {1: 1, 5: 2, 6: 3}.get(api.step + 1)
                        api.counts["received"] += 1
                        if next_revision != target_revision:
                            api.handle(method, target, body, "connection", request)
                            api.counts["completed"] += 1
                            continue
                        before = api.binding()
                        real_sync = os.fsync

                        def fail_sync(
                            fd: int,
                            target_kind: str = target_kind,
                            real_sync: Callable[[int], None] = real_sync,
                        ) -> None:
                            kind = (
                                "directory"
                                if stat.S_ISDIR(os.fstat(fd).st_mode)
                                else "file"
                            )
                            if kind == target_kind:
                                raise OSError("unit_publication_sync")
                            real_sync(fd)

                        with (
                            patch.object(os, "fsync", fail_sync),
                            self.assertRaises(OSError),
                        ):
                            api.handle(method, target, body, "connection", request)
                        self.assertEqual(api.binding(), before)
                        self.assertTrue(api._b2u_publication_failed)
                        self.assertTrue(
                            (root / f"effect-{target_revision}.json").exists()
                        )
                        admitted = api.counts["admitted"]
                        with self.assertRaises(c.Invalid):
                            api.handle(method, target, body, "connection", request)
                        self.assertEqual(api.counts["admitted"], admitted)
                        self.assertEqual(api.counts["effects"], target_revision - 1)
                        break
                    else:
                        self.fail("fixed mutation was not reached")


if __name__ == "__main__":
    # Discovery retains all old profiles and includes configured-removal regressions.
    unittest.main()
