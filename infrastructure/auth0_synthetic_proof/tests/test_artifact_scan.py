"""Full detector format, encoding, malformed-container and inventory controls."""

from __future__ import annotations

import base64
import importlib.util
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    import contract


def _load_sources() -> None:
    root = Path(__file__).resolve().parents[1]
    for name in ("contract", "artifact_scan"):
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


class ArtifactTests(unittest.TestCase):
    def test_state_lock_metadata_is_scanned_json_not_state(self) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lock = root / ".terraform.tfstate.lock.info"
            value: c.Record = {
                "ID": "synthetic-lock",
                "Operation": "OperationTypeApply",
                "Info": self.canaries()["old"],
                "Who": "synthetic-owner",
                "Version": c.TF_VERSION,
                "Created": "2026-09-09T00:00:00Z",
                "Path": "terraform.tfstate",
            }
            literal = c.encode(value)
            write_private(lock, literal)
            scanner = Scanner(self.canaries())
            metadata = scanner.artifact(lock)
            self.assertEqual(metadata["format"], "JSON")
            self.assertEqual(metadata["check"], "match")
            self.assertTrue(scanner.matches)
            self.assertEqual(lock.read_bytes(), literal)
            for name in ("terraform.tfstate", "terraform.tfstate.backup", "tfstate"):
                path = root / name
                write_private(path, literal)
                with (
                    self.subTest(name=name),
                    self.assertRaisesRegex(c.Invalid, "^state_version$"),
                ):
                    Scanner(self.canaries()).artifact(path)
            for raw in (b"", b"{", b'{"Info":1,"Info":2}'):
                lock.write_bytes(raw)
                with self.subTest(raw=raw), self.assertRaises(c.Invalid):
                    Scanner(self.canaries()).artifact(lock)

    def test_absolute_tmp_has_retained_output_backing(self) -> None:
        import contract as c
        from isolation import namespace_policy

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bundle = root / "bundle"
            (bundle / "provenance").mkdir(parents=True)
            (bundle / "provenance/runtime-libraries.json").write_bytes(b"[]")
            evidence = root / "evidence"
            (evidence / "outputs/tmp").mkdir(parents=True, mode=0o700)
            policy = namespace_policy(bundle, root / "source", evidence, 9)
            self.assertNotIn("--tmpfs", policy)
            index = policy.index(str(evidence / "outputs/tmp"))
            self.assertEqual(
                policy[index - 1 : index + 2],
                ["--bind", str(evidence / "outputs/tmp"), "/tmp"],
            )
            self.assertEqual(c.BUDGETS["effects_aggregate"], 3)

    def test_tmp_controls_do_not_exempt_distinct_normal_files(self) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tmp").mkdir(mode=0o700)
            literal = (self.canaries()["old"] + " " + self.canaries()["new"]).encode()
            write_private(root / "tmp/absolute-canary.txt", literal)
            scanner = Scanner(self.canaries())
            metadata = scanner.inventory(root, set(), root, unsafe_tmp=True)
            self.assertFalse(scanner.matches)
            self.assertEqual(c.mapping(metadata[0])["check"], "match")
            normal = Scanner(self.canaries())
            normal.inventory(root, set(), root)
            self.assertTrue(normal.matches)
            write_private(root / "tmp/distinct-same-bytes.txt", literal)
            scanner = Scanner(self.canaries())
            scanner.inventory(root, set(), root, unsafe_tmp=True)
            self.assertTrue(scanner.matches)

    def test_tmp_empty_clean_unknown_size_format_and_links(self) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        for defect in ("clean", "symlink", "hardlink", "size", "format", "permission"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "tmp").mkdir(mode=0o700)
                self.assertEqual(
                    Scanner(self.canaries()).inventory(root, set(), root), []
                )
                path = root / "tmp/unexpected"
                write_private(path, b"clean")
                if defect == "symlink":
                    (root / "tmp/link").symlink_to(path)
                elif defect == "hardlink":
                    os.link(path, root / "tmp/link")
                elif defect == "size":
                    with path.open("r+b") as stream:
                        stream.truncate(16777217)
                elif defect == "format":
                    path.write_bytes(bytes((255,)))
                elif defect == "permission":
                    path.chmod(0o644)
                scanner = Scanner(self.canaries())
                if defect == "clean":
                    metadata = scanner.inventory(root, set(), root)
                    self.assertFalse(c.mapping(metadata[0])["expected"])
                    self.assertFalse(scanner.matches)
                else:
                    with self.assertRaises(c.Invalid):
                        scanner.inventory(root, set(), root)

    def test_declared_inputs_reject_unknown_changed_and_linked_bytes(self) -> None:
        import contract as c
        from artifact_scan import verify_input_inventory
        from isolation import write_private

        for defect in ("clean", "unknown", "changed", "symlink", "hardlink"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                literal = self.canaries()["old"].encode()
                path = root / "synthetic-input.json"
                write_private(path, literal)
                declared: c.Record = {"synthetic-input.json": c.sha256(literal)}
                if defect == "unknown":
                    write_private(root / "engine-added", b"clean")
                elif defect == "changed":
                    path.write_bytes(b"changed")
                elif defect == "symlink":
                    path.unlink()
                    path.symlink_to(root / "absent")
                elif defect == "hardlink":
                    os.link(path, root / "second")
                    declared["second"] = c.sha256(literal)
                if defect == "clean":
                    self.assertEqual(len(verify_input_inventory(root, declared)), 1)
                else:
                    with self.assertRaises(c.Invalid):
                        verify_input_inventory(root, declared)

    def canaries(self) -> dict[str, str]:
        """Fixed synthetic values; no native grant or real provider authority."""
        return {
            "old": "gmi_old_0123456789abcdef0123456789abcdef",
            "new": "gmi_new_fedcba9876543210fedcba9876543210",
        }

    def test_artifact_encoding_cache_preserves_bounds_and_matches(self) -> None:
        from unittest.mock import patch

        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            journal = root / "supervisor.jsonl"
            row: c.Record = {f"field_{index}": "repeated_value" for index in range(32)}
            write_private(journal, c.encode(row) * 2000)
            scanner = Scanner(self.canaries())
            self.assertEqual(scanner.artifact(journal)["check"], "clear")
            self.assertGreater(scanner.nodes, 66000)
            self.assertLess(scanner.nodes, 100000)
            self.assertLessEqual(scanner.inspected_bytes, 4194304)
            for name in ("first.txt", "second.txt"):
                path = root / name
                write_private(path, self.canaries()["old"].encode())
                self.assertEqual(scanner.artifact(path)["check"], "match")
                self.assertEqual(scanner.matches, {"old"})
            with (
                patch(
                    "artifact_scan.time.monotonic", return_value=scanner.started + 31
                ),
                self.assertRaisesRegex(c.Invalid, "scanner_deadline"),
            ):
                scanner.inspect(self.canaries()["old"].encode())

        scanner = Scanner(self.canaries())
        with self.assertRaisesRegex(c.Invalid, "decode_limit"):
            scanner.json_value([None] * 100000)
        scanner = Scanner(self.canaries())
        scanner.inspect(b"." * 4194304)
        self.assertEqual(scanner.inspected_bytes, 4194304)
        scanner.inspect(b"different")
        self.assertNotIn((b"different", 0), scanner.inspected)
        self.assertEqual(scanner.inspected_bytes, 4194304)
        for _ in range(2):
            with self.assertRaisesRegex(c.Invalid, "encoding_candidate_limit"):
                Scanner(self.canaries()).inspect(b"A" * 4194305)

    def test_complete_retained_detector_corpus(self) -> None:
        import contract as c
        from artifact_scan import detector_controls

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "corpus"
            results = detector_controls(root, self.canaries())
            self.assertEqual(len(results), len(list(root.iterdir())))
            names = {c.mapping(item)["control"] for item in results}
            self.assertTrue(
                {
                    "saved-plan",
                    "state-private",
                    "state-private-null",
                    "state-private-scalars",
                    "state-private-whitespace",
                    "state-private-null-trailing",
                    "state-private-nonfinite",
                    "protobuf-private",
                    "protobuf-dynamic",
                    "msgpack-refinement",
                    "double-base64",
                    "old-only",
                    "new-only",
                    "negative",
                }
                <= names
            )
            for item in results:
                record = c.mapping(item)
                self.assertEqual(record["outer_control"], "pass")
                if record["expected_invalid"]:
                    self.assertEqual(record["child_exit"], 2)

    def test_old_and_new_across_every_bounded_encoding(self) -> None:
        from artifact_scan import Scanner

        data = " ".join(self.canaries().values()).encode()
        for payload in (
            data,
            data.decode().encode("utf-16-le"),
            data.decode().encode("utf-16-be"),
            base64.b64encode(data),
            base64.urlsafe_b64encode(data).rstrip(b"="),
            data.hex().encode(),
            b"".join(b"%%%02x" % byte for byte in data),
            base64.b64encode(base64.b64encode(data)),
        ):
            with self.subTest(size=len(payload)):
                scanner = Scanner(self.canaries())
                scanner.text(payload)
                self.assertEqual(scanner.matches, {"old", "new"})

    def test_unknown_encodings_do_not_gain_an_unbounded_claim(self) -> None:
        from artifact_scan import Scanner

        data = " ".join(self.canaries().values()).encode()
        scanner = Scanner(self.canaries())
        scanner.text(base64.b64encode(base64.b64encode(base64.b64encode(data))))
        self.assertEqual(scanner.matches, set())

    def test_private_base64_is_decoded_and_unsupported_payload_is_invalid(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        value: c.Record = {
            "private": base64.b64encode(
                c.encode({key: value for key, value in self.canaries().items()})
            ).decode()
        }
        scanner = Scanner(self.canaries())
        scanner.json(c.encode(value))
        self.assertEqual(scanner.matches, {"old", "new"})
        for payload in (b"\xff\xc1", b"\xc0\xc0", b"\xd4\x07\x00"):
            with self.subTest(payload=payload), self.assertRaises(c.Invalid):
                Scanner(self.canaries()).private(payload, 0)

    def test_private_json_scalar_and_whitespace_grammar(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        for payload in (b"null", b" true ", b"false", b"17", b"-1.25", b" \r\n{}\t"):
            with self.subTest(payload=payload):
                scanner = Scanner(self.canaries())
                scanner.private(payload, 0)
                self.assertEqual(scanner.matches, set())
        for payload in (b"null trailing", b"[1e999]", b'{"x":1,"x":2}', b" \n "):
            with self.subTest(payload=payload), self.assertRaises(c.Invalid):
                Scanner(self.canaries()).private(payload, 0)

    def test_messagepack_numbers_maps_binary_and_refinement_validation(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        scanner = Scanner(self.canaries())
        self.assertEqual(
            scanner.msgpack(
                b"\x94\xc0\xc3\xd0\xfe\xcb" + bytes.fromhex("3ff0000000000000")
            ),
            [None, True, -2, 1.0],
        )
        for payload in (
            b"\x82\xa1a\x01\xa1a\x02",
            b"\xc7\x03\x0c\x81\x07\x01",
            b"\xc7\x03\x0c\x81\x02\x01",
            b"\xcb" + bytes.fromhex("7ff8000000000000"),
            b"\xc1",
        ):
            with self.subTest(payload=payload), self.assertRaises(c.Invalid):
                Scanner(self.canaries()).msgpack(payload)

    def test_zip_rejects_duplicate_traversal_unknown_and_missing_entries(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        for name in ("../outside", "/absolute", "unknown", "tfplan"):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as archive:
                archive.writestr(name, b"synthetic")
            with self.subTest(name=name), self.assertRaises(c.Invalid):
                Scanner(self.canaries()).plan(stream.getvalue())
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("tfplan", b"x")
            with self.assertWarns(UserWarning):
                archive.writestr("tfplan", b"y")
        with self.assertRaises(c.Invalid):
            Scanner(self.canaries()).plan(stream.getvalue())

    def test_zip_crc_and_truncation_do_not_return_zero_match(self) -> None:
        import contract as c
        from artifact_scan import Scanner, detector_controls

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "corpus"
            detector_controls(root, self.canaries())
            data = bytearray((root / "saved-plan.control").read_bytes())
            header_name_length = int.from_bytes(data[26:28], "little")
            header_extra_length = int.from_bytes(data[28:30], "little")
            data[30 + header_name_length + header_extra_length] ^= 0x40
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).plan(bytes(data))
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).plan(bytes(data[:-5]))

    def test_required_missing_files_unknown_binary_and_hardlinks(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bundle = root / "bundle"
            bundle.mkdir()
            outputs = root / "outputs"
            outputs.mkdir(mode=0o700)
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).inventory(outputs, {"state.tfstate"}, bundle)
            path = outputs / "crash.dump"
            path.write_bytes(b"\xff\xff\x81")
            path.chmod(0o600)
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).inventory(outputs, set(), bundle)
            path.write_bytes(b"ordinary text")
            os.link(path, outputs / "linked")
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).inventory(outputs, set(), bundle)

    def test_arbitrary_external_symlink_is_never_the_mirror_exception(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            outputs = root / "outputs"
            outputs.mkdir(mode=0o700)
            (outputs / "linux_amd64").symlink_to(root, target_is_directory=True)
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).inventory(outputs, set(), root)

    def test_ordinary_artifact_and_decoded_scalar_limits(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "oversized.stdout"
            with path.open("wb") as output:
                output.truncate(16777217)
            with self.assertRaises(c.Invalid):
                Scanner(self.canaries()).artifact(path)
        with self.assertRaises(c.Invalid):
            Scanner(self.canaries()).msgpack(b"\xdb\x00\x40\x00\x01")
        with self.assertRaises(c.Invalid):
            c.strict_json('"' + "x" * 4194305 + '"')

    def test_no_redaction_or_field_filtering_before_scan(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        data = c.encode(
            {
                "ordinary": {"unlisted": self.canaries()["old"]},
                "sensitive_attributes": [],
                "outputs": self.canaries()["new"],
            }
        )
        before = c.sha256(data)
        scanner = Scanner(self.canaries())
        scanner.json(data)
        self.assertEqual(scanner.matches, {"old", "new"})
        self.assertEqual(c.sha256(data), before)

    def test_optional_absence_and_artifact_references_are_explicit(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "work").mkdir(mode=0o700)
            path = root / "work/main.tf"
            path.write_text("# fixed synthetic fixture")
            path.chmod(0o600)
            records = Scanner(self.canaries()).inventory(root, {"work/main.tf"}, root)
            absent = [
                c.mapping(record)
                for record in records
                if not c.mapping(record)["exists"]
            ]
            self.assertEqual(len(absent), 4)
            for record in records:
                c.reference(c.mapping(record)["logical_class"])
            for record in absent:
                self.assertIsNone(record["bytes"])
                self.assertIsNone(record["sha256"])
                self.assertFalse(record["expected"])
                self.assertEqual(record["check"], "absent")

    def test_repeated_canary_marks_every_artifact(self) -> None:
        from artifact_scan import Scanner

        with tempfile.TemporaryDirectory() as folder:
            scanner = Scanner(self.canaries())
            for name in ("first.stdout", "second.stdout"):
                path = Path(folder) / name
                path.write_text(self.canaries()["old"])
                self.assertEqual(scanner.artifact(path)["check"], "match")
            self.assertEqual(scanner.matches, {"old"})


class LifecycleArtifactTests(unittest.TestCase):
    def canaries(self) -> dict[str, str]:
        return {
            name: "unit_" + name + "_" + str(index) * 48
            for index, name in enumerate(
                (
                    "token",
                    "initial_secret",
                    "login_v1",
                    "same_marker_changed",
                    "login_v2",
                    "old",
                    "new",
                ),
                1,
            )
        }

    def test_exact_old_44_and_new_11_controls_use_existing_scanner(self) -> None:
        import contract as c
        from artifact_scan import detector_controls, lifecycle_controls

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "controls"
            legacy = detector_controls(root, self.canaries())
            current = lifecycle_controls(root, self.canaries())
            self.assertEqual(len(legacy), 44)
            self.assertEqual(
                [c.mapping(item)["control"] for item in current],
                list(c.LIFECYCLE_CONTROL_IDS),
            )
            self.assertEqual(len(list(root.iterdir())), 55)
            records = {
                c.string(c.mapping(item)["control"]): c.mapping(item)
                for item in current
            }
            expected = {
                "lifecycle-current-v1": ["login_v1"],
                "lifecycle-current-v2": ["login_v2"],
                "lifecycle-backup-old-only": ["login_v1"],
                "lifecycle-plan-prev-old-only": ["login_v1"],
                "lifecycle-config-diagnostic": ["same_marker_changed"],
                "lifecycle-all-five": sorted(
                    (
                        "token",
                        "initial_secret",
                        "login_v1",
                        "same_marker_changed",
                        "login_v2",
                    )
                ),
                "lifecycle-negative": [],
            }
            for name, channels in expected.items():
                self.assertEqual(records[name]["detected"], channels)
                self.assertEqual(records[name]["child_exit"], 0)
                self.assertFalse(records[name]["expected_invalid"])
            for name in c.LIFECYCLE_CONTROL_IDS[-4:]:
                self.assertEqual(records[name]["child_exit"], 2)
                self.assertTrue(records[name]["expected_invalid"])
                self.assertEqual(records[name]["outer_control"], "pass")

    def test_all_five_in_normal_tmp_and_shm_remain_leaks(self) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        values = {
            name: value
            for name, value in self.canaries().items()
            if name not in ("old", "new")
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("tmp", "shm"):
                (root / name).mkdir(mode=0o700)
                write_private(
                    root / name / "engine-output.txt",
                    " ".join(values.values()).encode(),
                )
            scanner = Scanner(self.canaries())
            records = scanner.inventory(root, set(), root)
            self.assertEqual(scanner.matches, set(values))
            self.assertEqual(len(records), 2)
            self.assertTrue(
                all(c.mapping(record)["check"] == "match" for record in records)
            )

    def test_snapshot_retains_original_before_overwrite_and_detects_missing_copy(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner, copy_checkpoint_outputs, verify_snapshot_copy
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            live = root / "LC/outputs"
            live.mkdir(parents=True, mode=0o700)
            for name in ("work", "home", "tfdata", "tmp", "shm"):
                (live / name).mkdir(mode=0o700)
            write_private(live / "work/main.tf", b"# synthetic fixture\n")
            write_private(live / "tmp/retained.txt", b"original")
            checkpoint = root / "checkpoints/LC1_version"
            checkpoint.mkdir(parents=True, mode=0o700)
            scanner = Scanner(self.canaries())
            records, size = copy_checkpoint_outputs(
                live,
                checkpoint / "outputs",
                root,
                "LC1_version",
                scanner,
                root / "unused-bundle",
                {"work/main.tf"},
            )
            self.assertGreater(size, 0)
            self.assertFalse(scanner.matches)
            self.assertEqual(
                len([item for item in records if c.mapping(item)["check"] == "absent"]),
                5,
            )
            copy = checkpoint / "outputs/tmp/retained.txt"
            raw = copy.read_bytes()
            (live / "tmp/retained.txt").write_bytes(b"new bytes")
            self.assertEqual(copy.read_bytes(), raw)
            verify_snapshot_copy(copy, c.sha256(raw), len(raw))
            copy.write_bytes(b"tampered")
            with self.assertRaises(c.Invalid):
                verify_snapshot_copy(copy, c.sha256(raw), len(raw))
            with self.assertRaisesRegex(c.Invalid, "snapshot_copy_missing"):
                verify_snapshot_copy(checkpoint / "missing", c.sha256(raw), len(raw))
            with self.assertRaises(c.Invalid):
                copy_checkpoint_outputs(
                    live,
                    checkpoint / "outputs",
                    root,
                    "LC1_version",
                    Scanner(self.canaries()),
                    root,
                    set(),
                )

    def test_snapshot_empty_state_partial_required_and_link_rejection(self) -> None:
        import contract as c
        from artifact_scan import Scanner, copy_checkpoint_outputs, state_binding
        from isolation import write_private

        for defect in ("empty", "missing", "symlink", "hardlink", "unqualified-mirror"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                live = root / "LC/outputs"
                live.mkdir(parents=True, mode=0o700)
                (live / "work").mkdir(mode=0o700)
                write_private(live / "work/main.tf", b"# fixture\n")
                write_private(live / "work/terraform.tfstate", b"")
                parent = root / "checkpoint"
                parent.mkdir(mode=0o700)
                if defect == "empty":
                    self.assertEqual(
                        state_binding(
                            live / "work/terraform.tfstate", allow_empty=True
                        )["format"],
                        "empty_shell",
                    )
                    with self.assertRaises(c.Invalid):
                        state_binding(live / "work/terraform.tfstate")
                    records, _ = copy_checkpoint_outputs(
                        live,
                        parent / "outputs",
                        root,
                        "LC1_version",
                        Scanner(self.canaries()),
                        root,
                        {"work/main.tf"},
                    )
                    self.assertIn(
                        "empty_shell", [c.mapping(item)["format"] for item in records]
                    )
                    continue
                if defect == "symlink":
                    (live / "work/link").symlink_to(root / "missing")
                    with self.assertRaises(c.Invalid):
                        state_binding(live / "work/link")
                elif defect == "hardlink":
                    os.link(live / "work/main.tf", live / "work/link")
                elif defect == "unqualified-mirror":
                    (live / "work/linux_amd64").symlink_to("/toolchain/" + c.MIRROR)
                required = (
                    {"work/nonexistent"} if defect == "missing" else {"work/main.tf"}
                )
                with self.assertRaises(c.Invalid):
                    copy_checkpoint_outputs(
                        live,
                        parent / "outputs",
                        root,
                        "LC1_version",
                        Scanner(self.canaries()),
                        root,
                        required,
                    )

    def test_registry_closed_producer_path_hash_and_append_only_generations(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import registry_extends, verify_registry
        from isolation import input_role, write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_private(root / "hosts", b"127.0.0.1 localhost\n")
            entry: c.Record = {
                "path": "hosts",
                "sha256": c.sha256((root / "hosts").read_bytes()),
                "type": "file",
                "bytes": (root / "hosts").stat().st_size,
                "producer": "worker",
                "checkpoint_id": None,
                "class": "helper",
            }
            registry: c.Record = {"schema": c.REGISTRY_SCHEMA, "entries": [entry]}
            self.assertEqual(verify_registry(root, registry, "LC"), registry)
            registry_extends({"schema": c.REGISTRY_SCHEMA, "entries": []}, registry)
            for defect in (
                {"producer": "server"},
                {"sha256": "0" * 64},
                {"bytes": True},
                {"class": "unsafe_control"},
                {"extra": None},
            ):
                with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                    verify_registry(
                        root,
                        {"schema": c.REGISTRY_SCHEMA, "entries": [{**entry, **defect}]},
                        "LC",
                    )
            invalid_generations: list[c.Record] = [
                {"schema": c.REGISTRY_SCHEMA, "entries": []},
                {"schema": c.REGISTRY_SCHEMA, "entries": [entry, entry]},
            ]
            for changed in invalid_generations:
                with self.assertRaises(c.Invalid):
                    registry_extends(registry, changed)
            for name in (
                "terraform.tfstate",
                "unknown-engine-output.json",
                "../hosts",
                "checkpoints/LC3_apply/apply-process.json",
            ):
                with self.assertRaises(c.Invalid):
                    input_role(name, "LC")
            self.assertEqual(
                input_role("checkpoints/LC5_apply/apply-process.json", "LC"),
                ("supervisor", "helper"),
            )
            self.assertEqual(
                input_role("response-19.http", "LC"), ("server", "wire_effect_custody")
            )
            with self.assertRaises(c.Invalid):
                input_role("response-19.http", "Q1")

    def test_saved_apply_rejects_stale_input_marker_plan_and_repeat(self) -> None:
        import contract as c
        from artifact_scan import bind_saved_lifecycle_apply
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "lc5-advance.tfplan"
            write_private(path, b"unit plan identity")
            state: c.Record = {
                "exists": True,
                "format": "tfstate_v4",
                "sha256": "1" * 64,
                "bytes": 100,
                "lineage": "unit-lineage",
                "serial": 4,
                "marker": 1,
                "resource_ids": {
                    name: "gmi-synthetic-client" for name in c.RESOURCE_ADDRESSES
                },
            }
            binding: c.Record = {
                "registry_sha256": "2" * 64,
                "token_channel": "T",
                "login_channel": "V2",
                "marker": 2,
                "domain_ref": "synthetic-endpoint",
                "hcl_sha256": "3" * 64,
                "lock_sha256": "4" * 64,
                "plan_sha256": c.sha256(path.read_bytes()),
            }
            plan: c.Record = {
                "path": path.name,
                "sha256": c.sha256(path.read_bytes()),
                "bytes": path.stat().st_size,
                "state": state,
                "input_binding": {**binding, "plan_sha256": None},
                "consumed": False,
                "never_consumable": False,
            }
            for defect in (
                "state",
                "hcl",
                "lock",
                "marker",
                "login",
                "size",
                "hash",
                "repeat",
                "diagnostic",
                "stage",
                "extra",
            ):
                candidate = c.mapping(c.strict_json(c.encode(plan)))
                inputs = dict(binding)
                before = dict(state)
                stage = "LC5"
                if defect == "state":
                    before["serial"] = 5
                elif defect in ("hcl", "lock"):
                    inputs[defect + "_sha256"] = "9" * 64
                elif defect == "marker":
                    inputs["marker"] = 1
                elif defect == "login":
                    inputs["login_channel"] = "V1"
                elif defect == "size":
                    candidate["bytes"] = 1
                elif defect == "hash":
                    candidate["sha256"] = "8" * 64
                elif defect == "repeat":
                    candidate["consumed"] = True
                elif defect == "diagnostic":
                    candidate["never_consumable"] = True
                elif defect == "stage":
                    stage = "LC3"
                else:
                    candidate["unregistered"] = None
                with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                    bind_saved_lifecycle_apply(path, candidate, inputs, before, stage)
            self.assertIs(
                bind_saved_lifecycle_apply(path, plan, binding, state, "LC5"), plan
            )
            self.assertTrue(plan["consumed"])
            with self.assertRaises(c.Invalid):
                bind_saved_lifecycle_apply(path, plan, binding, state, "LC5")

    def test_refresh_only_plan_uses_complete_refreshed_prior_state(self) -> None:
        import contract as c
        from artifact_scan import lifecycle_plan_document

        for stage, marker in (("LC4", 1), ("LC6", 2)):
            prior: c.Record = {
                "terraform_version": c.TF_VERSION,
                "values": {
                    "root_module": {
                        "resources": [
                            {
                                "address": c.RESOURCE_ADDRESSES[0],
                                "mode": "managed",
                                "values": {"id": "gmi-synthetic-client"},
                            },
                            {
                                "address": c.RESOURCE_ADDRESSES[1],
                                "mode": "managed",
                                "values": {
                                    "id": "gmi-synthetic-client",
                                    "client_id": "gmi-synthetic-client",
                                    "authentication_method": "client_secret_basic",
                                    "client_secret_wo_version": marker,
                                },
                            },
                        ]
                    }
                },
            }
            plan: c.Record = {
                "terraform_version": c.TF_VERSION,
                "complete": True,
                "errored": False,
                "planned_values": {"root_module": {}},
                "prior_state": prior,
            }
            lifecycle_plan_document(c.encode(plan), stage)
            lifecycle_plan_document(c.encode({**plan, "resource_changes": []}), stage)
            defects: list[c.Record] = [
                {"prior_state": None},
                {"complete": False},
                {"complete": 1},
                {"errored": True},
                {"resource_drift": [{}]},
                {"deferred_changes": [{}]},
                {"output_changes": {"extra": {}}},
                {"planned_values": {"root_module": {"resources": []}}},
                {
                    "resource_changes": [
                        {
                            "address": c.RESOURCE_ADDRESSES[0],
                            "change": {"actions": ["no-op"]},
                        }
                    ]
                },
            ]
            for defect in defects:
                with (
                    self.subTest(stage=stage, defect=defect),
                    self.assertRaises(c.Invalid),
                ):
                    lifecycle_plan_document(c.encode({**plan, **defect}), stage)
            wrong = c.mapping(c.strict_json(c.encode(plan)))
            values = c.mapping(c.mapping(wrong["prior_state"])["values"])
            resources = c.sequence(c.mapping(values["root_module"])["resources"])
            c.mapping(c.mapping(resources[1])["values"])["client_secret_wo_version"] = (
                3 - marker
            )
            with self.assertRaises(c.Invalid):
                lifecycle_plan_document(c.encode(wrong), stage)
            resources.pop()
            with self.assertRaises(c.Invalid):
                lifecycle_plan_document(c.encode(wrong), stage)

    def test_only_approved_nine_field_lc2_drift_is_accepted(self) -> None:
        import contract as c
        from artifact_scan import (
            lifecycle_plan_document,
            validate_c5_drift,
            validate_lifecycle_drift,
        )

        before: c.Record = {
            "id": "gmi-synthetic-client",
            "client_id": "gmi-synthetic-client",
            "name": "fixed",
            "is_first_party": True,
            "allowed_clients": None,
            "allowed_logout_urls": None,
            "allowed_origins": None,
            "async_approval_notification_channels": None,
            "client_aliases": None,
            "client_metadata": None,
            "organization_discovery_methods": None,
            "web_origins": None,
            "jwt_configuration": [{"alg": "RS256", "scopes": None}],
        }
        after: c.Record = {
            "id": "gmi-synthetic-client",
            "client_id": "gmi-synthetic-client",
            "name": "fixed",
            "is_first_party": True,
            "allowed_clients": [],
            "allowed_logout_urls": [],
            "allowed_origins": [],
            "async_approval_notification_channels": [],
            "client_aliases": [],
            "client_metadata": {},
            "organization_discovery_methods": [],
            "web_origins": [],
            "jwt_configuration": [{"alg": "RS256", "scopes": {}}],
        }
        mask_before: c.Record = {"jwt_configuration": [{}], "signing_keys": True}
        mask_after: c.Record = {
            "allowed_clients": [],
            "allowed_logout_urls": [],
            "allowed_origins": [],
            "async_approval_notification_channels": [],
            "client_aliases": [],
            "client_metadata": {},
            "organization_discovery_methods": [],
            "web_origins": [],
            "jwt_configuration": [{"scopes": {}}],
            "signing_keys": True,
        }
        drift: c.Record = {
            "address": c.RESOURCE_ADDRESSES[0],
            "mode": "managed",
            "type": "auth0_client",
            "name": "synthetic",
            "provider_name": "registry.terraform.io/auth0/auth0",
            "change": {
                "actions": ["update"],
                "before": before,
                "after": after,
                "after_unknown": {},
                "before_sensitive": mask_before,
                "after_sensitive": mask_after,
            },
        }
        original = c.encode(drift)
        validate_lifecycle_drift([drift], "LC2")
        validate_c5_drift([drift], "N")
        for c5_stage in c.C5_STAGES:
            validate_c5_drift([], c5_stage)
            if c5_stage != "N":
                with self.assertRaises(c.Invalid):
                    validate_c5_drift([drift], c5_stage)
        for invalid_stage in ("LC2", "initial", ""):
            with self.assertRaises(c.Invalid):
                validate_c5_drift([], invalid_stage)
        self.assertEqual(c.encode(drift), original)
        for stage in c.LIFECYCLE_STAGES:
            validate_lifecycle_drift([], stage)
            if stage != "LC2":
                with self.assertRaises(c.Invalid):
                    validate_lifecycle_drift([drift], stage)
        invalid_records: list[c.JSON] = [None, {}, [drift, drift]]
        for raw in invalid_records:
            with self.assertRaises(c.Invalid):
                validate_lifecycle_drift(raw, "LC2")
            with self.assertRaises(c.Invalid):
                validate_c5_drift(raw, "N")
        for defect in (
            "resource",
            "extra",
            "unknown",
            "action",
            "import",
            "new_field",
            "changed_field",
            "wrong_type",
            "missing_normalization",
            "already_empty",
            "scopes",
            "sensitive_change",
            "sensitive_missing",
            "boolean_number",
        ):
            broken = c.mapping(c.strict_json(original))
            change = c.mapping(broken["change"])
            values = c.mapping(change["after"])
            if defect == "resource":
                broken["address"] = c.RESOURCE_ADDRESSES[1]
            elif defect == "extra":
                broken["unexpected"] = None
            elif defect == "unknown":
                change["after_unknown"] = {"name": True}
            elif defect == "action":
                change["actions"] = ["delete", "create"]
            elif defect == "import":
                change["importing"] = {"id": "extra"}
            elif defect == "new_field":
                values["extra"] = []
            elif defect == "changed_field":
                values["name"] = "changed"
            elif defect == "wrong_type":
                values["allowed_clients"] = {}
            elif defect == "missing_normalization":
                values["client_aliases"] = None
            elif defect == "already_empty":
                c.mapping(change["before"])["allowed_clients"] = []
            elif defect == "scopes":
                c.mapping(c.sequence(values["jwt_configuration"])[0])["scopes"] = {
                    "new": "scope"
                }
            elif defect == "sensitive_change":
                c.mapping(change["after_sensitive"])["signing_keys"] = False
            elif defect == "sensitive_missing":
                c.mapping(change["after_sensitive"]).pop("client_metadata")
            else:
                values["is_first_party"] = 1
            with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                validate_lifecycle_drift([broken], "LC2")
            with self.subTest(c5_defect=defect), self.assertRaises(c.Invalid):
                validate_c5_drift([broken], "N")
            self.assertEqual(c.encode(drift), original)
        credentials: c.Record = {"client_secret_wo_version": 1}
        plan: c.Record = {
            "terraform_version": c.TF_VERSION,
            "complete": True,
            "errored": False,
            "resource_drift": [drift],
            "resource_changes": [
                {
                    "address": c.RESOURCE_ADDRESSES[0],
                    "change": {"actions": ["no-op"], "after": after},
                },
                {
                    "address": c.RESOURCE_ADDRESSES[1],
                    "change": {"actions": ["no-op"], "after": credentials},
                },
            ],
            "planned_values": {
                "root_module": {
                    "resources": [
                        {"address": c.RESOURCE_ADDRESSES[0], "values": after},
                        {"address": c.RESOURCE_ADDRESSES[1], "values": credentials},
                    ]
                }
            },
        }
        lifecycle_plan_document(c.encode(plan), "LC2")
        changes = c.sequence(plan["resource_changes"])
        c.mapping(c.mapping(changes[0])["change"])["actions"] = ["update"]
        with self.assertRaises(c.Invalid):
            lifecycle_plan_document(c.encode(plan), "LC2")


class C5ArtifactTests(unittest.TestCase):
    """Only fixed synthetic documents and private temporary originals."""

    def test_full_union_encodings_preserve_channels_and_independent_copies(
        self,
    ) -> None:
        from artifact_scan import Scanner

        values = {
            "channel_" + str(index): "gmi_union_" + format(index, "048x")
            for index in range(68)
        }
        values["same_bytes_other_channel"] = values["channel_0"]
        with tempfile.TemporaryDirectory() as folder:
            scanner = Scanner(values)
            expected_bytes = 0
            for encoding in ("ascii", "utf-16-le", "utf-16-be"):
                raw = (" ".join(values.values()) + "\n").encode(encoding)
                for copy in ("first", "second"):
                    path = Path(folder) / (encoding + "-" + copy + ".txt")
                    path.write_bytes(raw)
                    record = scanner.artifact(path)
                    expected_bytes += len(raw)
                    self.assertEqual(record["check"], "match")
                    self.assertEqual(record["bytes"], len(raw))
                    self.assertEqual(scanner.matches, set(values))
            self.assertEqual(scanner.case_bytes, expected_bytes)

    @staticmethod
    def state_document(marker: int) -> contract.Record:
        import contract

        return {
            "terraform_version": contract.TF_VERSION,
            "values": {
                "root_module": {
                    "resources": [
                        {
                            "address": address,
                            "mode": "managed",
                            "values": {
                                "id": "gmi-synthetic-client",
                                **(
                                    {
                                        "client_id": "gmi-synthetic-client",
                                        "authentication_method": "client_secret_basic",
                                        "client_secret_wo_version": marker,
                                    }
                                    if index == 1
                                    else {}
                                ),
                            },
                        }
                        for index, address in enumerate(contract.RESOURCE_ADDRESSES)
                    ]
                }
            },
        }

    def test_c5_plans_states_and_saved_apply_binding(self) -> None:
        import contract as c
        from artifact_scan import (
            bind_saved_lifecycle_apply,
            c5_plan_document,
            c5_state_document,
        )
        from isolation import write_private

        for stage in c.C5_STAGES:
            marker = 2 if stage == "U" else 1
            state = self.state_document(marker)
            c5_state_document(c.encode(state), stage)
            resources = c.sequence(
                c.mapping(c.mapping(state["values"])["root_module"])["resources"]
            )
            changes: list[c.JSON] = []
            for index, raw_resource in enumerate(resources):
                values = c.mapping(c.mapping(raw_resource)["values"])
                before = {**values, "client_secret_wo_version": 1} if index else values
                changes.append(
                    {
                        "address": c.RESOURCE_ADDRESSES[index],
                        "mode": "managed",
                        "provider_name": "registry.terraform.io/auth0/auth0",
                        "change": {
                            "actions": [
                                "create"
                                if stage == "B"
                                else "update"
                                if stage == "U" and index
                                else "no-op"
                            ],
                            "before": before,
                            "after": values,
                        },
                    }
                )
            plan: c.Record = {
                "terraform_version": c.TF_VERSION,
                "complete": True,
                "errored": False,
                "resource_changes": [] if stage == "R" else changes,
                "planned_values": {
                    "root_module": {} if stage == "R" else {"resources": resources}
                },
                "prior_state": state,
            }
            c5_plan_document(c.encode(plan), stage)
            if stage == "N":
                for change_defect in (
                    {"after_unknown": {"name": True}},
                    {"importing": {"id": "unexpected"}},
                    {"replace_paths": [["name"]]},
                    {"after": {"name": "changed"}},
                    {"actions": ["update"]},
                ):
                    broken = c.mapping(c.strict_json(c.encode(plan)))
                    first_change = c.mapping(
                        c.mapping(c.sequence(broken["resource_changes"])[0])["change"]
                    )
                    first_change.update(cast(c.Record, change_defect))
                    with (
                        self.subTest(change_defect=change_defect),
                        self.assertRaises(c.Invalid),
                    ):
                        c5_plan_document(c.encode(broken), stage)
            defects: tuple[c.Record, ...] = (
                {"complete": 1},
                {"errored": True},
                {"resource_drift": [{}]},
                {"output_changes": {"unexpected": {}}},
                {"deferred_changes": [{}]},
            )
            for defect in defects:
                with (
                    self.subTest(stage=stage, defect=defect),
                    self.assertRaises(c.Invalid),
                ):
                    c5_plan_document(c.encode({**plan, **defect}), stage)
            if stage == "R":
                with self.assertRaises(c.Invalid):
                    c5_plan_document(c.encode({**plan, "prior_state": None}), stage)
            elif stage == "U":
                after = c.mapping(c.mapping(changes[1])["change"])
                after["after"] = {
                    **c.mapping(after["after"]),
                    "authentication_method": "none",
                }
                with self.assertRaises(c.Invalid):
                    c5_plan_document(c.encode(plan), stage)

            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / c.C5_PLAN_FILES[stage]
                write_private(path, b"synthetic saved-plan identity")
                binding: c.Record = {
                    "registry_sha256": "1" * 64,
                    "token_channel": "T",
                    "login_channel": "V2" if stage == "U" else "V1",
                    "marker": marker,
                    "domain_ref": "synthetic-endpoint",
                    "hcl_sha256": "2" * 64,
                    "lock_sha256": "3" * 64,
                    "plan_sha256": c.sha256(path.read_bytes()),
                }
                absent: c.Record = {
                    key: False
                    if key == "exists"
                    else "absent"
                    if key == "format"
                    else None
                    for key in c.STATE_KEYS
                }
                saved: c.Record = {
                    "path": path.name,
                    "sha256": binding["plan_sha256"],
                    "bytes": path.stat().st_size,
                    "state": absent,
                    "input_binding": {**binding, "plan_sha256": None},
                    "consumed": False,
                    "never_consumable": False,
                }
                with self.assertRaises(c.Invalid):
                    bind_saved_lifecycle_apply(path, saved, binding, absent, stage)
                for case in c.C5_CASES:
                    candidate = c.mapping(c.strict_json(c.encode(saved)))
                    bind_saved_lifecycle_apply(
                        path, candidate, binding, absent, stage, c5_case=case
                    )
                    with self.assertRaises(c.Invalid):
                        bind_saved_lifecycle_apply(
                            path, candidate, binding, absent, stage, c5_case=case
                        )

    def test_c5_registry_and_physical_snapshot_custody(self) -> None:
        import contract as c
        from artifact_scan import (
            Scanner,
            copy_checkpoint_outputs,
            registry_extends,
            verify_input_inventory,
            verify_registry,
            verify_snapshot_copy,
        )
        from isolation import input_role, write_private

        values = {
            name: "unit-c5-" + name + "-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            for name in ("token", "initial_secret", "login_v1", "login_v2")
        }
        raw = c.encode(cast(c.Record, values))
        for case in c.C5_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                inputs = root / case / "inputs"
                inputs.mkdir(parents=True, mode=0o700)
                write_private(inputs / "synthetic-inputs.json", raw)
                entry: c.Record = {
                    "path": "synthetic-inputs.json",
                    "sha256": c.sha256(raw),
                    "type": "file",
                    "bytes": len(raw),
                    "producer": "worker",
                    "checkpoint_id": None,
                    "class": "helper",
                }
                registry: c.Record = {
                    "schema": c.C5_REGISTRY_SCHEMA,
                    "entries": [entry],
                }
                self.assertEqual(
                    verify_registry(inputs, registry, case, c5=True), registry
                )
                self.assertEqual(
                    len(
                        verify_input_inventory(
                            inputs, {"synthetic-inputs.json": c.sha256(raw)}
                        )
                    ),
                    1,
                )
                registry_extends(
                    {"schema": c.C5_REGISTRY_SCHEMA, "entries": []}, registry, c5=True
                )
                for defect in (
                    {"sha256": "0" * 64},
                    {"bytes": True},
                    {"class": "unsafe_control"},
                    {"producer": "server"},
                    {"checkpoint_id": "LC1_apply"},
                    {"unexpected": None},
                ):
                    with self.subTest(defect=defect), self.assertRaises(c.Invalid):
                        verify_registry(
                            inputs,
                            {
                                "schema": c.C5_REGISTRY_SCHEMA,
                                "entries": [{**entry, **defect}],
                            },
                            case,
                            c5=True,
                        )
                with self.assertRaises(c.Invalid):
                    verify_registry(inputs, registry, case)
                with self.assertRaises(c.Invalid):
                    registry_extends(
                        registry,
                        {"schema": c.C5_REGISTRY_SCHEMA, "entries": []},
                        c5=True,
                    )
                for name in (
                    "terraform.tfstate",
                    "engine-created.json",
                    "checkpoints/LC1_apply/apply-process.json",
                ):
                    with self.subTest(path=name), self.assertRaises(c.Invalid):
                        input_role(name, case)
                self.assertEqual(
                    input_role(
                        "checkpoints/" + case + "_U_apply/apply-process.json", case
                    ),
                    ("supervisor", "helper"),
                )
                self.assertEqual(
                    input_role("response-15.http", case),
                    ("server", "wire_effect_custody"),
                )

                live = root / case / "outputs"
                live.mkdir(mode=0o700)
                for name in ("work", "home", "tfdata", "tmp", "shm"):
                    (live / name).mkdir(mode=0o700)
                write_private(live / "tmp/first.json", raw)
                write_private(live / "shm/second.json", raw)
                write_private(live / "work/crash.log", b"retained recovery output")
                destination = root / "checkpoint"
                destination.mkdir(mode=0o700)
                scanner = Scanner(values)
                records, size = copy_checkpoint_outputs(
                    live,
                    destination / "outputs",
                    root,
                    case + "_N_plan",
                    scanner,
                    root / "unused-bundle",
                    {"tmp/first.json", "shm/second.json"},
                    c5_case=case,
                    operation_failed=True,
                )
                self.assertEqual(scanner.matches, set(values))
                self.assertEqual(size, 2 * len(raw) + len(b"retained recovery output"))
                matches = [
                    c.mapping(item)
                    for item in records
                    if c.mapping(item)["check"] == "match"
                ]
                self.assertEqual(len(matches), 2)
                self.assertEqual(
                    {item["copy_sha256"] for item in matches}, {c.sha256(raw)}
                )
                self.assertEqual(len({item["copy_path"] for item in matches}), 2)
                copy = destination / "outputs/tmp/first.json"
                (live / "tmp/first.json").write_bytes(b"changed original")
                self.assertEqual(copy.read_bytes(), raw)
                verify_snapshot_copy(copy, c.sha256(raw), len(raw))
                copy.write_bytes(b"changed snapshot")
                with self.assertRaises(c.Invalid):
                    verify_snapshot_copy(copy, c.sha256(raw), len(raw))
                with self.assertRaises(c.Invalid):
                    verify_snapshot_copy(
                        destination / "missing", c.sha256(raw), len(raw)
                    )
                (inputs / "synthetic-inputs.json").write_bytes(b"changed input")
                with self.assertRaises(c.Invalid):
                    verify_registry(inputs, registry, case, c5=True)

    def test_c5_public_saved_binding_rejects_each_mutated_identity(self) -> None:
        import contract as c
        from artifact_scan import bind_saved_c5_apply
        from isolation import write_private

        for case in c.C5_CASES:
            for stage in c.C5_STAGES:
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    path = Path(folder) / c.C5_PLAN_FILES[stage]
                    write_private(path, b"unit saved identity")
                    state: c.Record = {
                        key: False
                        if key == "exists"
                        else "absent"
                        if key == "format"
                        else None
                        for key in c.STATE_KEYS
                    }
                    channel, marker = c.c5_input(stage)
                    binding: c.Record = {
                        "registry_sha256": "1" * 64,
                        "token_channel": "T",
                        "login_channel": channel,
                        "marker": marker,
                        "domain_ref": "synthetic-endpoint",
                        "hcl_sha256": "2" * 64,
                        "lock_sha256": "3" * 64,
                        "plan_sha256": c.sha256(path.read_bytes()),
                    }
                    saved: c.Record = {
                        "path": path.name,
                        "sha256": binding["plan_sha256"],
                        "bytes": path.stat().st_size,
                        "state": state,
                        "input_binding": {**binding, "plan_sha256": None},
                        "consumed": False,
                        "never_consumable": False,
                    }
                    for field in (
                        "hcl_sha256",
                        "lock_sha256",
                        "plan_sha256",
                        "login_channel",
                        "marker",
                    ):
                        changed = dict(binding)
                        changed[field] = (
                            3
                            if field == "marker"
                            else ("D" if field == "login_channel" else "9" * 64)
                        )
                        candidate = c.mapping(c.strict_json(c.encode(saved)))
                        with self.subTest(field=field), self.assertRaises(c.Invalid):
                            bind_saved_c5_apply(
                                path, candidate, changed, state, stage, case
                            )
                        self.assertIs(candidate["consumed"], False)
                    candidate = c.mapping(c.strict_json(c.encode(saved)))
                    with self.assertRaises(c.Invalid):
                        bind_saved_c5_apply(
                            path, candidate, binding, state, "LC1", case
                        )
                    self.assertIs(
                        bind_saved_c5_apply(
                            path, candidate, binding, state, stage, case
                        ),
                        candidate,
                    )
                    with self.assertRaises(c.Invalid):
                        bind_saved_c5_apply(
                            path, candidate, binding, state, stage, case
                        )


class B2ResponseOriginalTests(unittest.TestCase):
    def test_all_twenty_two_bound_originals_and_tampering(self) -> None:
        import contract as c
        from artifact_scan import b2_response_observation, verify_b2_responses
        from synthetic_api import (
            CLIENT_PATH,
            b2_configuration,
            b2_create_request,
            b2_response,
        )

        total = 0
        with tempfile.TemporaryDirectory() as folder:
            for case in c.B2_CASES:
                inputs = Path(folder) / case / "inputs"
                inputs.mkdir(parents=True, mode=0o700)
                public, ca = "unit-public-server", "unit-public-ca"
                for name, content in (("server.pem", public), ("ca.pem", ca)):
                    (inputs / name).write_text(content)
                    (inputs / name).chmod(0o600)
                canaries = {
                    label: "gmi_" + label + "_" + "a" * 48
                    for label in c.b2_channel_roles(case)
                }
                configuration = b2_configuration(case, ca, canaries)
                create = b2_create_request(configuration)
                effect: c.Record = {
                    **create,
                    "client_id": "gmi-synthetic-client",
                    "client_secret": canaries["G"],
                }
                effect_path = inputs / "effect-1.json"
                effect_path.write_bytes(c.encode(effect))
                effect_path.chmod(0o600)
                number = 0
                for row in (item for item in c.B2_COMMANDS if item.case_id == case):
                    observations: list[c.JSON] = []
                    for ordinal, step in enumerate(
                        c.B2_WINDOWS.get(row.checkpoint, ()), 1
                    ):
                        number += 1
                        total += 1
                        is_create = step == "CREATE"
                        body = c.encode(create) if is_create else b""
                        target = "/api/v2/clients" if is_create else CLIENT_PATH
                        method = "POST" if is_create else "GET"
                        request = (
                            f"{method} {target} HTTP/1.1\r\nHost: 127.0.0.1:12345\r\n"
                            f"Authorization: Bearer {canaries['T']}\r\n"
                            f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
                        ).encode() + body
                        response_body = c.encode(
                            b2_response(case, row.stage, public, canaries)
                        )
                        status = 201 if is_create else 200
                        response = (
                            f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
                            f"Content-Length: {len(response_body)}\r\n\r\n"
                        ).encode() + response_body
                        request_path = inputs / f"request-{number}.http"
                        response_path = inputs / f"response-{number}.http"
                        for path, data in (
                            (request_path, request),
                            (response_path, response),
                        ):
                            path.write_bytes(data)
                            path.chmod(0o600)
                        observation = b2_response_observation(
                            row.checkpoint,
                            ordinal,
                            request_path,
                            response_path,
                            effect_path,
                            public,
                            configuration,
                            canaries,
                        )
                        observations.append(observation)
                        self.assertEqual(observation["flatten_target"], not is_create)
                        self.assertEqual(
                            observation["request_sha256"], c.sha256(request)
                        )
                        self.assertEqual(
                            observation["response_sha256"], c.sha256(response)
                        )
                        self.assertEqual(
                            observation["effect_ref"], case + "/inputs/effect-1.json"
                        )
                        changed_body = c.encode(
                            {
                                **b2_response(case, row.stage, public, canaries),
                                "unexpected": "field",
                            }
                        )
                        response_path.write_bytes(
                            (
                                f"HTTP/1.1 {status} OK\r\nContent-Type: application/json\r\n"
                                f"Content-Length: {len(changed_body)}\r\n\r\n"
                            ).encode()
                            + changed_body
                        )
                        with self.assertRaises(c.Invalid):
                            b2_response_observation(
                                row.checkpoint,
                                ordinal,
                                request_path,
                                response_path,
                                effect_path,
                                public,
                                configuration,
                                canaries,
                            )
                        response_path.write_bytes(response)
                    self.assertEqual(
                        verify_b2_responses(
                            inputs, row.checkpoint, observations, canaries
                        ),
                        observations,
                    )
                    if observations:
                        with self.assertRaises(c.Invalid):
                            verify_b2_responses(
                                inputs, row.checkpoint, observations[:-1], canaries
                            )
                        with self.assertRaises(c.Invalid):
                            verify_b2_responses(
                                inputs, row.checkpoint, observations * 2, canaries
                            )
                self.assertEqual(number, 5 if case in ("B2P", "B2H") else 4)
        self.assertEqual(total, 22)


class B2LocationTests(unittest.TestCase):
    def test_literal_and_escaped_json_tokens_keep_exact_original_spans(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        marker = "gmi_HS_" + "a" * 48
        expected: c.Record = {
            "literal": marker,
            "escaped": marker,
            "unicode": "snow-" + chr(0x96EA),
            "direct": "snow-" + chr(0x96EA),
            "quote": 'a"b',
            "slash": "a" + chr(92) + "b",
            "control": "a" + chr(10) + "b",
        }
        raw = c.encode(expected)
        literal = b'"escaped":"' + marker.encode("ascii") + b'"'
        escaped = b'"escaped":"' + bytes([92]) + b"u0067" + marker[1:].encode() + b'"'
        self.assertEqual(raw.count(literal), 1)
        raw = raw.replace(literal, escaped)
        quoted = b'"direct":"snow-' + bytes([92]) + b'u96ea"'
        self.assertEqual(raw.count(quoted), 1)
        raw = raw.replace(quoted, b'"direct":"snow-' + chr(0x96EA).encode() + b'"')
        scanner = Scanner({"HS": marker}, collect_locations=True)
        self.assertEqual(scanner.json(raw), expected)
        owners = scanner.byte_owners[(None, "")]
        self.assertEqual(len(owners), 14)
        for start, stop, member, path, kind, quoted_value in owners:
            self.assertIsNone(member)
            self.assertEqual(kind, "json_pointer")
            self.assertTrue(quoted_value)
            field = path.split("/")[1]
            self.assertEqual(
                c.strict_json(raw[start:stop]),
                field if path.endswith("/@key") else expected[field],
            )
        self.assertEqual(
            [
                row["location"]
                for row in scanner.occurrences
                if row["location_kind"] == "json_pointer"
            ],
            ["/escaped", "/literal"],
        )
        self.assertEqual(scanner.matches, {"HS"})
        self.assertLessEqual(scanner.inspected_bytes, 4194304)

    def test_token_binding_rejects_missing_mismatch_and_invalid_literals(self) -> None:
        import re

        import contract as c
        from artifact_scan import Scanner

        for value, raw, code in (
            ("value", b"", "b2_json_token_missing"),
            ("value", b'"other"', "b2_json_token_binding"),
            ("value", b'"' + bytes([92]) + b'u006fther"', "b2_json_token_binding"),
            ("a" + chr(10) + "b", b'"a' + bytes([10]) + b'b"', "malformed_json"),
            ("a" + chr(0) + "b", b'"a' + bytes([0]) + b'b"', "malformed_json"),
            ("a" + chr(92) + "b", b'"a' + bytes([92]) + b'b"', "b2_json_token_binding"),
            ('a"b', b'"a"b"', "malformed_json"),
        ):
            with self.subTest(value=value, raw=raw):
                scanner = Scanner({}, collect_locations=True)
                scanner.byte_owners[(None, "")] = []
                tokens = re.finditer(rb".+", raw, flags=re.DOTALL)
                with self.assertRaisesRegex(c.Invalid, "^" + code + "$"):
                    scanner.json_scalar(value, tokens, "")
                self.assertEqual(scanner.byte_owners[(None, "")], [])

    def test_literal_fast_binding_preserves_strict_root_rejection(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        # Whole-document strict_json remains the prerequisite for all tokens.
        for raw in (
            b'{"a":"one","a":"two"}',
            b'{"a":"value"} "surplus"',
            b'{"a":"unterminated}',
            b'{"a":"line' + bytes([10]) + b'break"}',
            b'{"a":"' + bytes([92]) + b'q"}',
        ):
            with self.subTest(raw=raw), self.assertRaises(c.Invalid):
                Scanner({}, collect_locations=True).json(raw)
        # Scanner.json decodes UTF-8 before calling strict_json.
        with self.assertRaises(UnicodeDecodeError):
            Scanner({}, collect_locations=True).json(b'{"a":"' + bytes([255]) + b'"}')

    def test_each_cached_occurrence_and_1200_physical_copies_remain_visible(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        marker = "gmi_HS_" + "a" * 48
        value = marker + " " + marker
        raw = c.encode({"left": value, "right": value}) * 2
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scanner = Scanner({"HS": marker}, collect_locations=True)
            physical: dict[str, tuple[str, int]] = {}
            for index in range(1200):
                path = root / f"copy-{index:04d}.jsonl"
                write_private(path, raw)
                metadata = scanner.artifact(path)
                self.assertEqual(metadata["check"], "match")
                self.assertEqual(metadata["completeness"], "complete")
                leaves = [
                    row
                    for row in scanner.occurrences
                    if row["location_kind"] == "json_pointer"
                ]
                self.assertEqual(len(leaves), 8)
                for line in (1, 2):
                    for field in ("left", "right"):
                        positions = [
                            row["position"]
                            for row in leaves
                            if row["location"] == f"/@line/{line}/{field}"
                        ]
                        self.assertEqual(
                            positions, ["ascii:0", "ascii:" + str(len(marker) + 1)]
                        )
                physical[path.name] = (c.string(metadata["sha256"]), len(leaves))
                self.assertEqual(scanner.matches, {"HS"})
                self.assertLessEqual(scanner.inspected_bytes, 4194304)
            self.assertEqual(len(physical), 1200)
            self.assertEqual(sum(row[1] for row in physical.values()), 9600)
            self.assertEqual(scanner.case_bytes, 1200 * len(raw))
            self.assertEqual(len(list(root.iterdir())), len(physical))

    def test_encoded_keys_private_and_public_values_keep_distinct_locations(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner

        marker = "gmi_HE_" + "b" * 48
        raw = marker.encode("ascii")
        for encoded in (
            raw,
            base64.b64encode(raw),
            base64.b64encode(base64.b64encode(raw)),
            raw.hex().encode("ascii"),
            b"".join(b"%%%02x" % byte for byte in raw),
        ):
            scanner = Scanner({"HE": marker}, collect_locations=True)
            scanner.json(c.encode({"a": encoded.decode(), "b": encoded.decode()}))
            for path in ("/a", "/b"):
                self.assertTrue(
                    any(row["location"] == path for row in scanner.occurrences)
                )
            self.assertEqual(scanner.matches, {"HE"})
        scanner = Scanner({"HE": marker}, collect_locations=True)
        scanner.json(
            c.encode(
                {
                    marker: "public-certificate",
                    "private": base64.b64encode(c.encode({"x": marker})).decode(
                        "ascii"
                    ),
                }
            )
        )
        self.assertTrue(
            any(
                c.string(row["location"]).endswith("/@key")
                for row in scanner.occurrences
            )
        )
        self.assertTrue(
            any(row["location"] == "/private/@private/x" for row in scanner.occurrences)
        )
        public = Scanner({"HE": marker}, collect_locations=True)
        public.json(c.encode({"cert": "public-certificate", "encryption_key": {}}))
        self.assertEqual(public.occurrences, [])
        self.assertEqual(public.matches, set())

    def test_protobuf_and_messagepack_preserve_ordinal_and_identity_paths(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        def varint(value: int) -> bytes:
            result = bytearray()
            while value >= 128:
                result.append((value & 127) | 128)
                value >>= 7
            result.append(value)
            return bytes(result)

        def field(number: int, payload: bytes) -> bytes:
            return varint((number << 3) | 2) + varint(len(payload)) + payload

        marker = ("gmi_HE_" + "b" * 48).encode("ascii")
        packed = b"\x92" + (b"\xd9" + bytes([len(marker)]) + marker) * 2
        dynamic = field(1, packed)
        variable = field(1, b"b2_encryption_config") + field(2, dynamic)
        plan = b"\x08\x03" + field(2, variable) + field(14, c.TF_VERSION.encode())
        scanner = Scanner({"HE": marker.decode()}, collect_locations=True)
        scanner.protobuf(plan)
        prefix = "/Plan/2/0/Variable/2/0/Dynamic/1/0/MessagePack/"
        self.assertEqual(
            [
                row["location"]
                for row in scanner.occurrences
                if c.string(row["location"]).startswith(prefix)
            ],
            [prefix + "0", prefix + "1"],
        )
        self.assertEqual(
            scanner.protobuf_fields["/Plan/2/0/Variable"][1], b"b2_encryption_config"
        )
        self.assertEqual(scanner.matches, {"HE"})
        with self.assertRaisesRegex(c.Invalid, "b2_protobuf_duplicate_identity"):
            Scanner({"HE": marker.decode()}, collect_locations=True).protobuf(
                field(1, packed) * 2, "Dynamic"
            )


class B2ParsedOriginTests(unittest.TestCase):
    def test_messagepack_unknowns_remain_distinct_from_known_null(self) -> None:
        from artifact_scan import Scanner
        from isolation import write_private

        raw = bytes.fromhex("93 c0 d4 00 00 c7 03 0c 81 01 c2")
        scanner = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
        self.assertEqual(scanner.msgpack(raw), [None, None, {1: False}])
        self.assertEqual(
            scanner.unknown_values,
            {
                (None, "/MessagePack/1"),
                (None, "/MessagePack/2"),
            },
        )
        self.assertEqual(
            scanner.unknown_refinements,
            {
                (None, "/MessagePack/2"): {1: False},
            },
        )
        self.assertEqual(
            scanner.decoded_values["/MessagePack"], [None, None, {1: False}]
        )
        self.assertNotIn((None, "/MessagePack/0"), scanner.unknown_values)
        legacy = Scanner({"T": "gmi_T_" + "a" * 48})
        self.assertEqual(legacy.msgpack(raw), [None, None, {1: False}])
        self.assertEqual(legacy.unknown_values, set())
        self.assertEqual(legacy.unknown_refinements, {})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "next.json"
            write_private(path, b"null")
            self.assertEqual(scanner.artifact(path)["check"], "clear")
            self.assertEqual(scanner.unknown_values, set())
            self.assertEqual(scanner.unknown_refinements, {})
            self.assertEqual(scanner.decoded_values, {})

    def test_raw_encoded_and_parsed_hits_bind_each_distinct_json_field(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        marker = "gmi_HE_" + "b" * 48
        secret = "gmi_T_" + "a" * 48
        for value in (marker, base64.b64encode(marker.encode()).decode()):
            document: c.Record = {
                "encryption_key": {"cert": value},
                "other": [value, value],
                "quoted/key~": {'"escaped"': secret},
            }
            scanner = Scanner({"HE": marker, "T": secret}, collect_locations=True)
            scanner.json(c.encode(document))
            originals = list(scanner.occurrences)
            origins = [scanner.resolved_origin(item) for item in originals]
            expected = {
                (None, "/encryption_key/cert", "json_pointer"),
                (None, "/other/0", "json_pointer"),
                (None, "/other/1", "json_pointer"),
                (None, '/quoted~1key~0/"escaped"', "json_pointer"),
            }
            self.assertEqual(set(origins), expected)
            for path in expected:
                self.assertGreaterEqual(origins.count(path), 2)
            self.assertEqual(scanner.occurrences, originals)
            self.assertEqual(scanner.matches, {"HE", "T"})
            self.assertEqual(scanner.json_documents[(None, "")], document)
            self.assertLessEqual(scanner.inspected_bytes, 4194304)

    def test_plan_wrapper_hits_resolve_to_each_member_and_messagepack_field(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        def varint(value: int) -> bytes:
            result = bytearray()
            while value >= 128:
                result.append((value & 127) | 128)
                value >>= 7
            return bytes(result) + bytes([value])

        def field(number: int, payload: bytes) -> bytes:
            return varint(number * 8 + 2) + varint(len(payload)) + payload

        marker = "gmi_HE_" + "b" * 48

        def packed_string(value: str) -> bytes:
            raw = value.encode()
            return b"\xd9" + bytes([len(raw)]) + raw

        packed = (
            b"\x82"
            + packed_string("cert")
            + packed_string(marker)
            + packed_string("unexpected")
            + packed_string(marker)
        )
        dynamic = field(1, packed)
        variable = field(1, b"b2_encryption_config") + field(2, dynamic)
        plan = b"\x08\x03" + field(2, variable) + field(14, c.TF_VERSION.encode())
        state: c.Record = {
            "version": 4,
            "terraform_version": c.TF_VERSION,
            "serial": 1,
            "lineage": "unit-lineage",
            "outputs": {},
            "resources": [{"encryption_key": {"cert": marker}}],
        }
        with tempfile.TemporaryDirectory() as folder:
            for compression in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                stream = io.BytesIO()
                with zipfile.ZipFile(stream, "w", compression=compression) as archive:
                    for name, content in (
                        ("tfplan", plan),
                        ("tfstate", c.encode(state)),
                        ("tfstate-prev", c.encode(state)),
                        ("tfconfig/modules.json", b"{}"),
                        ("tfconfig/m-root/main.tf", b"# unit source\n"),
                        (".terraform.lock.hcl", b"# unit lock\n"),
                    ):
                        archive.writestr(name, content)
                path = Path(folder) / f"unit-{compression}.tfplan"
                write_private(path, stream.getvalue())
                scanner = Scanner({"HE": marker}, collect_locations=True)
                self.assertEqual(scanner.artifact(path)["check"], "match")
                origins = [
                    scanner.resolved_origin(item) for item in scanner.occurrences
                ]
                prefix = "/Plan/2/0/Variable/2/0/Dynamic/1/0/MessagePack"
                self.assertEqual(
                    set(origins),
                    {
                        ("tfplan", prefix + "/cert", "decoded_value"),
                        ("tfplan", prefix + "/unexpected", "decoded_value"),
                        ("tfstate", "/resources/0/encryption_key/cert", "json_pointer"),
                        (
                            "tfstate-prev",
                            "/resources/0/encryption_key/cert",
                            "json_pointer",
                        ),
                    },
                )
                self.assertEqual(
                    scanner.decoded_values[prefix],
                    {"cert": marker, "unexpected": marker},
                )
                self.assertEqual(scanner.member_hashes["tfplan"], c.sha256(plan))
                self.assertEqual(
                    scanner.member_hashes["tfstate"], c.sha256(c.encode(state))
                )
                self.assertEqual(scanner.matches, {"HE"})

    def test_capture_json_selection_and_physical_copy_reset(self) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        marker = "gmi_HS_" + "c" * 48
        raw = c.encode({"signing_keys": [{"private_key": marker}]})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scanner = Scanner({"HS": marker}, collect_locations=True)
            for owner in ("first", "second"):
                path = root / owner / "capture/N/show_plan.stdout"
                for directory in (root / owner, path.parent.parent, path.parent):
                    directory.mkdir(mode=0o700)
                write_private(path, raw)
                result = scanner.artifact(path, json_output=True)
                self.assertEqual(result["sha256"], c.sha256(raw))
                self.assertEqual(set(scanner.json_documents), {(None, "")})
                self.assertEqual(
                    {scanner.resolved_origin(item) for item in scanner.occurrences},
                    {(None, "/signing_keys/0/private_key", "json_pointer")},
                )
            self.assertEqual(scanner.case_bytes, 2 * len(raw))
            human = root / "capture/N/plan.stdout"
            human.parent.parent.mkdir(mode=0o700)
            human.parent.mkdir(mode=0o700)
            write_private(human, raw)
            with self.assertRaisesRegex(c.Invalid, "b2_json_capture_owner"):
                scanner.artifact(human, json_output=True)
            self.assertEqual(scanner.artifact(human)["check"], "match")
            self.assertEqual(scanner.json_documents, {})
            self.assertTrue(
                any(
                    scanner.resolved_origin(item) is None
                    for item in scanner.occurrences
                )
            )

    def test_private_payload_and_duplicate_json_remain_unusable_origins(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        marker = "gmi_HS_" + "c" * 48
        payload = c.encode({"signing_keys": [{"private_key": marker}]})
        scanner = Scanner({"HS": marker}, collect_locations=True)
        scanner.json(c.encode({"private": base64.b64encode(payload).decode()}))
        paths = [
            result[1]
            for item in scanner.occurrences
            if (result := scanner.resolved_origin(item)) is not None
        ]
        self.assertTrue(paths)
        self.assertTrue(all(path.startswith("/private") for path in paths))
        broken = Scanner({"HS": marker}, collect_locations=True)
        with self.assertRaises(c.Invalid):
            broken.json(b'{"x":"' + marker.encode() + b'","x":0}')
        self.assertEqual(broken.matches, {"HS"})
        self.assertEqual(broken.json_documents, {})


class B2FieldFindingTests(unittest.TestCase):
    def test_own_channel_identity_survives_final_scan_namespace(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private

        # G17AD section 8 retains the declared channel and complete occurrence
        # identity when the parent reopens the same physical snapshot.
        channels = B2StateTests().channels("B2M")
        foreign = "gmi_HE_" + "d" * 48
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ref = "checkpoints/B2M_B_08/outputs/work/diagnostic.txt"
            path = root / ref
            path.parent.mkdir(parents=True, mode=0o700)
            write_private(path, (channels["G"] + " " + foreign).encode())
            observed: list[list[c.JSON]] = []
            for names in (
                {**channels, "B2H_HE": foreign},
                {
                    **{"B2M_" + key: value for key, value in channels.items()},
                    "B2H_HE": foreign,
                },
            ):
                scanner = Scanner(names, collect_locations=True)
                metadata = scanner.artifact(path)
                snapshot: c.Record = {
                    **metadata,
                    "original_path": "B2M/outputs/work/diagnostic.txt",
                    "copy_path": ref,
                    "copy_sha256": c.sha256(path.read_bytes()),
                    "mirror_target": None,
                    "mirror_target_sha256": None,
                }
                findings = b2_artifact_findings(
                    root,
                    scanner,
                    "B2M_B_08",
                    ref,
                    metadata,
                    "public-server",
                    snapshot=snapshot,
                )
                self.assertEqual(len(findings), len(scanner.occurrences))
                self.assertEqual(
                    {c.mapping(item)["channel"] for item in findings},
                    {"G", "B2H_HE"},
                )
                self.assertTrue(
                    all(c.mapping(item)["expected"] is False for item in findings)
                )
                self.assertEqual(
                    {c.mapping(item)["disposition"] for item in findings},
                    {"forbidden_secret", "unexpected_hazard"},
                )
                observed.append(findings)
            self.assertEqual(observed[0], observed[1])

    def test_all_state_rows_classify_only_the_fixed_hazard_fields(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private

        fixture = B2StateTests()
        for case in c.B2_CASES:
            for stage in c.B2_STAGES[case]:
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    ref = case + "/outputs/work/terraform.tfstate"
                    path = root / ref
                    path.parent.mkdir(parents=True, mode=0o700)
                    write_private(path, c.encode(fixture.state(case, stage, 41)))
                    scanner = Scanner(fixture.channels(case), collect_locations=True)
                    metadata = scanner.artifact(path)
                    checkpoint = next(
                        row.checkpoint
                        for row in c.B2_COMMANDS
                        if row.case_id == case
                        and row.stage == stage
                        and row.command == "apply"
                    )
                    findings = b2_artifact_findings(
                        root,
                        scanner,
                        checkpoint,
                        ref,
                        metadata,
                        "public-server",
                    )
                    hazardous = (
                        case == "B2S" and stage == "N" or case == "B2H" and stage != "E"
                    )
                    self.assertEqual(bool(findings), hazardous)
                    self.assertEqual(len(findings), len(scanner.occurrences))
                    self.assertTrue(
                        all(c.mapping(item)["expected"] is True for item in findings)
                    )
                    self.assertTrue(
                        all(c.mapping(item)["origin"] == "state" for item in findings)
                    )
                    self.assertEqual(
                        scanner.matches,
                        {"HS"}
                        if case == "B2S" and hazardous
                        else {"HE"}
                        if hazardous
                        else set(),
                    )

    def test_same_artifact_keeps_expected_extra_and_cross_case_secrets(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private
        from synthetic_api import b2_pem

        fixture = B2StateTests()
        own = fixture.channels("B2S")
        channels = {"B2S_" + key: value for key, value in own.items()}
        channels["B2H_HE"] = "gmi_HE_" + "d" * 48
        document = fixture.state("B2S", "N", 42)
        resource = c.mapping(c.sequence(document["resources"])[0])
        attributes = c.mapping(
            c.mapping(c.sequence(resource["instances"])[0])["attributes"]
        )
        attributes["unrelated"] = {
            "duplicate": [b2_pem(own["HS"]), b2_pem(own["HS"])],
            "token": own["T"],
            "response_only": own["ER"],
            "foreign": channels["B2H_HE"],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ref = "B2S/outputs/work/terraform.tfstate"
            path = root / ref
            path.parent.mkdir(parents=True, mode=0o700)
            write_private(path, c.encode(document))
            scanner = Scanner(channels, collect_locations=True)
            metadata = scanner.artifact(path)
            findings = [
                c.mapping(item)
                for item in b2_artifact_findings(
                    root,
                    scanner,
                    "B2S_N_03",
                    ref,
                    metadata,
                    "public-server",
                )
            ]
            self.assertEqual(len(findings), len(scanner.occurrences))
            self.assertEqual(len({c.encode(item) for item in findings}), len(findings))
            expected = [item for item in findings if item["expected"]]
            self.assertTrue(expected)
            self.assertTrue(all(item["channel"] == "HS" for item in expected))
            unexpected = [item for item in findings if not item["expected"]]
            self.assertEqual(
                {item["channel"] for item in unexpected},
                {"HS", "T", "ER", "B2H_HE"},
            )
            self.assertEqual(
                {item["disposition"] for item in unexpected},
                {"unexpected_hazard", "forbidden_secret"},
            )
            for index in (0, 1):
                self.assertTrue(
                    any(
                        "/unrelated/duplicate/" + str(index)
                        in c.string(item["location"])
                        for item in unexpected
                    )
                )
            self.assertEqual(scanner.matches, set(channels) - {"B2S_G"})

    def test_read_plan_origins_follow_refresh_and_clear_chronology(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private

        fixture = B2StateTests()
        for case in ("B2S", "B2H"):
            for stage in c.B2_STAGES[case][1:]:
                plan, _ = B2PlanTests().plan(case, stage)
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    ref = case + "/outputs/capture/" + stage + "/show_plan.stdout"
                    path = root / ref
                    path.parent.mkdir(parents=True, mode=0o700)
                    write_private(path, c.encode(plan))
                    scanner = Scanner(fixture.channels(case), collect_locations=True)
                    metadata = scanner.artifact(path, json_output=True)
                    checkpoint = case + "_" + stage + "_02"
                    findings = [
                        c.mapping(item)
                        for item in b2_artifact_findings(
                            root,
                            scanner,
                            checkpoint,
                            ref,
                            metadata,
                            "public-server",
                        )
                    ]
                    self.assertTrue(findings)
                    self.assertTrue(all(item["expected"] for item in findings))
                    origins = {item["origin"] for item in findings}
                    if case == "B2S" and stage == "R":
                        self.assertEqual(origins, {"plan_previous"})
                    elif case == "B2H" and stage == "E":
                        self.assertEqual(origins, {"plan_previous", "plan_variable"})
                    with self.assertRaisesRegex(
                        c.Invalid, "b2_future_artifact_command"
                    ):
                        b2_artifact_findings(
                            root,
                            scanner,
                            case + "_" + stage + "_01",
                            ref,
                            metadata,
                            "public-server",
                        )

    def test_extra_pem_bytes_wrong_certificate_and_wrong_state_stage_are_unexpected(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private

        fixture = B2StateTests()
        for mutation in ("suffix", "certificate", "bootstrap", "cleared"):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder)
                ref = "B2S/outputs/work/terraform.tfstate"
                path = root / ref
                path.parent.mkdir(parents=True, mode=0o700)
                document = fixture.state("B2S", "N", 42)
                resource = c.mapping(c.sequence(document["resources"])[0])
                attrs = c.mapping(
                    c.mapping(c.sequence(resource["instances"])[0])["attributes"]
                )
                signing = c.mapping(c.sequence(attrs["signing_keys"])[0])
                if mutation == "suffix":
                    signing["private_key"] = c.string(signing["private_key"]) + "extra"
                elif mutation == "certificate":
                    signing["cert"] = "different-public-certificate"
                write_private(path, c.encode(document))
                scanner = Scanner(fixture.channels("B2S"), collect_locations=True)
                metadata = scanner.artifact(path)
                checkpoint = (
                    "B2S_B_08"
                    if mutation == "bootstrap"
                    else "B2S_R_03"
                    if mutation == "cleared"
                    else "B2S_N_03"
                )
                findings = [
                    c.mapping(item)
                    for item in b2_artifact_findings(
                        root,
                        scanner,
                        checkpoint,
                        ref,
                        metadata,
                        "public-server",
                    )
                ]
                self.assertTrue(findings)
                self.assertTrue(
                    all(
                        item["expected"] is False
                        and item["disposition"] == "unexpected_hazard"
                        for item in findings
                    )
                )

    def test_each_snapshot_needs_its_own_scan_hash_and_exact_original_binding(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private

        fixture = B2StateTests()
        raw = c.encode(fixture.state("B2S", "N", 42))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original_ref = "B2S/outputs/work/terraform.tfstate"
            original = root / original_ref
            original.parent.mkdir(parents=True, mode=0o700)
            write_private(original, raw)
            scanner = Scanner(fixture.channels("B2S"), collect_locations=True)
            previous = scanner.artifact(original)
            copies: list[str] = []
            for checkpoint in ("B2S_N_03", "B2S_N_04"):
                ref = "checkpoints/" + checkpoint + "/outputs/work/terraform.tfstate"
                path = root / ref
                path.parent.mkdir(parents=True, mode=0o700)
                write_private(path, raw)
                snapshot: c.Record = {
                    **previous,
                    "original_path": original_ref,
                    "copy_path": ref,
                    "copy_sha256": c.sha256(raw),
                    "mirror_target": None,
                    "mirror_target_sha256": None,
                }
                with self.assertRaisesRegex(c.Invalid, "b2_finding_complete_original"):
                    b2_artifact_findings(
                        root,
                        scanner,
                        checkpoint,
                        ref,
                        previous,
                        "public-server",
                        snapshot=snapshot,
                    )
                metadata = scanner.artifact(path)
                findings = [
                    c.mapping(item)
                    for item in b2_artifact_findings(
                        root,
                        scanner,
                        checkpoint,
                        ref,
                        metadata,
                        "public-server",
                        snapshot=snapshot,
                    )
                ]
                self.assertTrue(findings)
                self.assertTrue(
                    all(
                        item["expected"] is True
                        and item["origin"] == "exact_copy"
                        and item["origin_ref"] == original_ref
                        and item["artifact_ref"] == ref
                        for item in findings
                    )
                )
                copies.append(ref)
                for key, value in (
                    ("copy_sha256", "0" * 64),
                    ("original_path", "B2H/outputs/work/terraform.tfstate"),
                ):
                    wrong = {**snapshot, key: value}
                    with self.assertRaises(c.Invalid):
                        b2_artifact_findings(
                            root,
                            scanner,
                            checkpoint,
                            ref,
                            metadata,
                            "public-server",
                            snapshot=wrong,
                        )
            self.assertEqual(len(set(copies)), 2)
            self.assertEqual(scanner.case_bytes, len(raw) * 3)

    def test_binary_variable_types_resource_actions_and_duplicate_owners(self) -> None:
        import contract as c
        from artifact_scan import (
            Scanner,
            b2_artifact_findings,
            b2_require_hazard_evidence,
        )
        from isolation import write_private
        from synthetic_api import b2_pem

        def varint(value: int) -> bytes:
            result = bytearray()
            while value >= 128:
                result.append((value & 127) | 128)
                value >>= 7
            return bytes(result) + bytes([value])

        def field(number: int, payload: bytes) -> bytes:
            return varint(number * 8 + 2) + varint(len(payload)) + payload

        def packed_string(value: str) -> bytes:
            raw = value.encode()
            return b"\xd9" + bytes([len(raw)]) + raw

        fixture = B2StateTests()
        marker = fixture.channels("B2H")["HE"]
        cert = b"\x81" + packed_string("cert") + packed_string(b2_pem(marker))
        attributes = b"\x81" + packed_string("encryption_key") + cert
        empty_state: c.Record = {
            "version": 4,
            "terraform_version": c.TF_VERSION,
            "serial": 0,
            "lineage": "unit-bootstrap",
            "outputs": {},
            "resources": [],
        }
        for defect in (
            "none",
            "extra",
            "wrong_type",
            "wrong_action",
            "duplicate_identity",
            "foreign_resource",
            "duplicate_variable",
        ):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as folder:
                type_json = (
                    b'["map","string"]'
                    if defect == "wrong_type"
                    else b'["object",{"cert":"string"}]'
                )
                typed = b"\x92\xc4" + bytes([len(type_json)]) + type_json + cert
                variable = field(1, b"b2_encryption_config") + field(2, field(1, typed))
                change = (
                    b"\x08"
                    + bytes([3 if defect == "wrong_action" else 1])
                    + field(2, field(1, attributes))
                )
                address = (
                    b"auth0_client.other"
                    if defect == "foreign_resource"
                    else b"auth0_client.synthetic"
                )
                resource = (
                    field(13, address)
                    + field(8, b'provider["registry.terraform.io/auth0/auth0"]')
                    + field(9, change)
                )
                if defect == "duplicate_identity":
                    resource += field(13, address)
                plan = (
                    b"\x08\x03"
                    + field(2, variable)
                    + field(3, resource)
                    + field(14, c.TF_VERSION.encode())
                )
                if defect in ("extra", "duplicate_variable"):
                    other = b"other" if defect == "extra" else b"b2_encryption_config"
                    plan += field(2, field(1, other) + field(2, field(1, typed)))
                stream = io.BytesIO()
                with zipfile.ZipFile(
                    stream, "w", compression=zipfile.ZIP_DEFLATED
                ) as archive:
                    for name, content in (
                        ("tfplan", plan),
                        ("tfstate", c.encode(empty_state)),
                        ("tfstate-prev", c.encode(empty_state)),
                        ("tfconfig/modules.json", b"{}"),
                        ("tfconfig/m-root/main.tf", b"# unit source\n"),
                        (".terraform.lock.hcl", b"# unit lock\n"),
                    ):
                        archive.writestr(name, content)
                root = Path(folder)
                ref = "B2H/outputs/work/b2-b-bootstrap.tfplan"
                path = root / ref
                path.parent.mkdir(parents=True, mode=0o700)
                write_private(path, stream.getvalue())
                scanner = Scanner(fixture.channels("B2H"), collect_locations=True)
                if defect in (
                    "wrong_action",
                    "duplicate_identity",
                    "foreign_resource",
                    "duplicate_variable",
                ):
                    with self.assertRaises(c.Invalid):
                        metadata = scanner.artifact(path)
                        b2_artifact_findings(
                            root,
                            scanner,
                            "B2H_B_06",
                            ref,
                            metadata,
                            "public-server",
                        )
                    self.assertEqual(scanner.matches, {"HE"})
                    self.assertTrue(scanner.occurrences)
                    continue
                metadata = scanner.artifact(path)
                findings = [
                    c.mapping(item)
                    for item in b2_artifact_findings(
                        root,
                        scanner,
                        "B2H_B_06",
                        ref,
                        metadata,
                        "public-server",
                    )
                ]
                self.assertEqual(len(findings), len(scanner.occurrences))
                self.assertTrue(any(item["expected"] for item in findings))
                self.assertEqual(
                    any(item["expected"] is False for item in findings),
                    defect in ("extra", "wrong_type"),
                )
                complete_findings: list[c.JSON] = list(findings)
                if defect == "none":
                    self.assertEqual(
                        {item["origin"] for item in findings},
                        {"plan_variable", "plan_value"},
                    )
                    b2_require_hazard_evidence("B2H_B_06", complete_findings, {ref})
                    for missing in ("plan_variable", "plan_value"):
                        with self.assertRaisesRegex(
                            c.Failure, "b2_required_hazard_missing"
                        ):
                            b2_require_hazard_evidence(
                                "B2H_B_06",
                                [
                                    item
                                    for item in complete_findings
                                    if c.mapping(item)["origin"] != missing
                                ],
                                {ref},
                            )
                    with self.assertRaisesRegex(
                        c.Invalid, "b2_required_hazard_original_missing"
                    ):
                        b2_require_hazard_evidence("B2H_B_06", complete_findings, set())
                else:
                    with self.assertRaisesRegex(
                        c.Failure, "b2_unexpected_output_secret"
                    ):
                        b2_require_hazard_evidence("B2H_B_06", complete_findings, {ref})
                self.assertEqual(scanner.matches, {"HE"})

    def test_missing_hazard_and_missing_original_have_distinct_failures(self) -> None:
        import contract as c
        from artifact_scan import b2_require_hazard_evidence

        for checkpoint in ("B2S_B_10", "B2H_B_05", "B2M_R_05", "B2C_R_05"):
            b2_require_hazard_evidence(checkpoint, [], set())
        for checkpoint, ref in (
            ("B2H_B_06", "B2H/outputs/work/b2-b-bootstrap.tfplan"),
            ("B2S_N_01", "B2S/outputs/work/b2-n-read.tfplan"),
        ):
            with self.assertRaisesRegex(
                c.Invalid, "b2_required_hazard_original_missing"
            ):
                b2_require_hazard_evidence(checkpoint, [], set())
            with self.assertRaisesRegex(c.Failure, "b2_required_hazard_missing"):
                b2_require_hazard_evidence(checkpoint, [], {ref})

    def test_human_output_and_filename_never_receive_field_origin(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_artifact_findings
        from isolation import write_private

        fixture = B2StateTests()
        marker = fixture.channels("B2H")["HE"]
        for name, raw in (
            ("plan.stdout", marker.encode()),
            (marker + ".txt", b"public"),
        ):
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                ref = "B2H/outputs/tmp/" + name
                path = root / ref
                path.parent.mkdir(parents=True, mode=0o700)
                write_private(path, raw)
                scanner = Scanner(fixture.channels("B2H"), collect_locations=True)
                metadata = scanner.artifact(path)
                findings = [
                    c.mapping(item)
                    for item in b2_artifact_findings(
                        root,
                        scanner,
                        "B2H_B_06",
                        ref,
                        metadata,
                        "public-server",
                    )
                ]
                self.assertTrue(findings)
                self.assertTrue(
                    all(
                        item["expected"] is False and item["origin"] == "unexpected"
                        for item in findings
                    )
                )


class B2ScannerFailureTests(unittest.TestCase):
    def test_stopped_empty_capture_retains_invalid_row_and_scans_suffix_first(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "B2M/outputs"
            capture = root / "capture/N/output.stdout"
            capture.parent.mkdir(parents=True, mode=0o700)
            (root / "capture").chmod(0o700)
            write_private(capture, b"")
            suffix = root / "capture/N/zz-suffix.txt"
            marker = "gmi_G_" + "a" * 48
            write_private(suffix, marker.encode("ascii"))
            retained: dict[str, c.Record] = {}
            failures: dict[str, str] = {}
            scanner = Scanner(
                {"G": marker},
                collect_locations=True,
                retained_artifacts=retained,
                retained_failed_occurrences={},
                stopped_json_captures={capture.absolute()},
                stopped_json_failures=failures,
            )
            rows = scanner.inventory(
                root,
                set(),
                Path(folder) / "unused-bundle",
                b2_checkpoint="B2M_N_04",
                b2_certificate="",
            )
            self.assertEqual(len(rows), 2)
            unknown = retained[capture.absolute().as_posix()]
            self.assertEqual(unknown["sha256"], c.sha256(b""))
            self.assertEqual(unknown["bytes"], 0)
            self.assertEqual(unknown["check"], "invalid")
            self.assertEqual(unknown["completeness"], "incomplete")
            self.assertEqual(
                failures, {capture.absolute().as_posix(): "malformed_json"}
            )
            self.assertEqual(retained[suffix.absolute().as_posix()]["check"], "match")
            self.assertEqual(scanner.matches, {"G"})
            self.assertEqual(capture.read_bytes(), b"")

    def test_stopped_capture_retains_partial_matches_and_rejects_wrong_owners(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        marker = "gmi_G_" + "a" * 48
        for payload in (b"", b"{", ('{"value":"' + marker + '"').encode("ascii")):
            for mode in (
                "bound",
                "unbound",
                "other_path",
                "no_failure_record",
                "no_retained_row",
                "wrong_file",
                "wrong_stage",
                "state",
                "plan",
            ):
                with (
                    self.subTest(payload=bool(payload), mode=mode),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    path = Path(folder) / "capture/N/output.stdout"
                    if mode == "wrong_file":
                        path = path.with_name("arbitrary.json")
                    elif mode == "wrong_stage":
                        path = path.parent.parent / "other/output.stdout"
                    elif mode in ("state", "plan"):
                        path = path.with_name(
                            "bad.tfstate" if mode == "state" else "bad.tfplan"
                        )
                    path.parent.mkdir(parents=True, mode=0o700)
                    write_private(path, payload)
                    retained: dict[str, c.Record] = {}
                    failures: dict[str, str] = {}
                    scanner = Scanner(
                        {"G": marker},
                        collect_locations=True,
                        retained_artifacts=None
                        if mode == "no_retained_row"
                        else retained,
                        retained_failed_occurrences={},
                        stopped_json_captures=set()
                        if mode == "unbound"
                        else {path.with_name("other.stdout").absolute()}
                        if mode == "other_path"
                        else {path.absolute()},
                        stopped_json_failures=None
                        if mode == "no_failure_record"
                        else failures,
                    )
                    if mode == "bound":
                        record = scanner.artifact(path, json_output=True)
                        self.assertEqual(record["completeness"], "incomplete")
                        self.assertEqual(record["sha256"], c.sha256(payload))
                        self.assertEqual(
                            record["check"],
                            "match" if marker.encode() in payload else "invalid",
                        )
                        self.assertEqual(
                            failures, {path.absolute().as_posix(): "malformed_json"}
                        )
                    else:
                        with self.assertRaises(c.Invalid):
                            scanner.artifact(path, json_output=True)
                        self.assertEqual(failures, {})
                    self.assertEqual(path.read_bytes(), payload)

    def test_decode_failure_preserves_earlier_and_current_matches(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            markers = {"T": "gmi_T_" + "a" * 48, "HE": "gmi_HE_" + "b" * 48}
            first = root / "first.json"
            malformed = root / "malformed.json"
            write_private(first, c.encode({"value": markers["T"]}))
            write_private(malformed, b'{"value":"' + markers["HE"].encode() + b'"')
            scanner = Scanner(markers, collect_locations=True)
            self.assertEqual(scanner.artifact(first)["check"], "match")
            with self.assertRaises(c.Invalid):
                scanner.artifact(malformed)
            self.assertEqual(scanner.matches, {"T", "HE"})
            self.assertTrue(any(row["channel"] == "HE" for row in scanner.occurrences))
            self.assertEqual(
                scanner.case_bytes, first.stat().st_size + malformed.stat().st_size
            )

    def test_cache_location_payload_cannot_spend_unreserved_bytes(self) -> None:
        from artifact_scan import Scanner

        marker = "gmi_HS_" + "a" * 48
        data = marker.encode()
        scanner = Scanner({"HS": marker}, collect_locations=True)
        scanner.inspected_bytes = 4194304 - len(data)
        # At the fixed depth limit there are no secondary candidate cache entries.
        scanner.inspect(data, layer=2)
        self.assertNotIn((data, 2), scanner.inspected)
        self.assertEqual(scanner.inspection_locations, {})
        self.assertEqual(scanner.matches, {"HS"})
        self.assertEqual(len(scanner.occurrences), 1)
        scanner.location_path = "/different"
        scanner.inspect(data, layer=2)
        self.assertEqual(len(scanner.occurrences), 2)
        self.assertEqual(scanner.occurrences[-1]["location"], "/different")
        self.assertLessEqual(scanner.inspected_bytes, 4194304)


class B2StateTests(unittest.TestCase):
    def test_resource_state_excludes_response_only_authentication_fields(self) -> None:
        # Pinned resource.go omits both fields; flatten.go:779-788 exposes
        # them only for the data source. API request/response checks are separate.
        import contract as c
        from artifact_scan import b2_state_original

        valid = self.state("B2M", "B", 1)
        instance = c.mapping(
            c.sequence(c.mapping(c.sequence(valid["resources"])[0])["instances"])[0]
        )
        attributes = c.mapping(instance["attributes"])
        attributes.pop("token_endpoint_auth_method", None)
        attributes.pop("client_secret", None)
        self.assertEqual(
            b2_state_original(
                c.encode(valid),
                "B2M",
                "B",
                "public-server",
                "public-ca",
                self.channels("B2M"),
                None,
            ),
            valid,
        )

    def test_sdk_state_metadata_is_source_bound_before_baseline_comparison(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_state_original

        # SDK v2.40.1 Resource.Apply uses schemaMapWithIdentity.Data with nil
        # meta, unlike the unit helper Resource.Data. Terraform 87488977
        # instance_object.go sorts config/schema sensitive paths for storage.
        valid = self.state("B2M", "B", 1)
        self.assertEqual(
            b2_state_original(
                c.encode(valid),
                "B2M",
                "B",
                "public-server",
                "public-ca",
                self.channels("B2M"),
                None,
            ),
            valid,
        )
        for mutation in (
            "private_missing",
            "private_empty",
            "private_planned",
            "marks_empty",
            "marks_reversed",
            "marks_duplicate",
        ):
            with self.subTest(mutation=mutation):
                value = c.mapping(c.strict_json(c.encode(valid)))
                instance = c.mapping(
                    c.sequence(
                        c.mapping(c.sequence(value["resources"])[0])["instances"]
                    )[0]
                )
                if mutation == "private_missing":
                    del instance["private"]
                elif mutation == "private_empty":
                    instance["private"] = "e30="
                elif mutation == "private_planned":
                    instance["private"] = base64.b64encode(
                        b'{"_new_extra_shim":{}}'
                    ).decode()
                elif mutation == "marks_empty":
                    instance["sensitive_attributes"] = []
                elif mutation == "marks_reversed":
                    instance["sensitive_attributes"] = list(
                        reversed(c.sequence(instance["sensitive_attributes"]))
                    )
                else:
                    marks = c.sequence(instance["sensitive_attributes"])
                    instance["sensitive_attributes"] = [*marks, marks[0]]
                with self.assertRaisesRegex(
                    c.Invalid, "b2_original_state_sdk_metadata"
                ):
                    b2_state_original(
                        c.encode(value),
                        "B2M",
                        "B",
                        "public-server",
                        "public-ca",
                        self.channels("B2M"),
                        None,
                    )

    def attributes(self, case: str, stage: str) -> contract.Record:
        import contract as c
        from synthetic_api import b2_pem

        public: list[c.JSON] = [{"cert": "public-server"}]
        hazard: list[c.JSON] = [
            {"cert": "public-server", "private_key": b2_pem("gmi_HS_" + "c" * 48)}
        ]
        fields: dict[str, tuple[list[c.JSON], c.JSON]] = {
            "B2M_B": ([], None),
            "B2M_N": ([], {}),
            "B2M_R": (public, {}),
            "B2P_B": (public, None),
            "B2P_N": ([], None),
            "B2P_R": ([], None),
            "B2P_E": ([], {}),
            "B2S_B": (public, None),
            "B2S_N": (hazard, {}),
            "B2S_R": ([], {}),
            "B2C_B": (public, {"cert": "public-ca"}),
            "B2C_N": (public, {"cert": "public-ca"}),
            "B2C_R": (public, {}),
            "B2H_B": (public, {"cert": b2_pem("gmi_HE_" + "c" * 48)}),
            "B2H_N": (public, {"cert": b2_pem("gmi_HE_" + "c" * 48)}),
            "B2H_R": (public, {"cert": b2_pem("gmi_HE_" + "c" * 48)}),
            "B2H_E": (public, {}),
        }
        signing, encryption = fields[case + "_" + stage]
        return {
            "id": "gmi-synthetic-client",
            "client_id": "gmi-synthetic-client",
            "name": "gmi-synthetic-client",
            "app_type": "regular_web",
            "is_first_party": True,
            "oidc_conformant": True,
            "grant_types": ["authorization_code"],
            "client_aliases": [],
            "allowed_logout_urls": [],
            "allowed_origins": [],
            "allowed_clients": [],
            "web_origins": [],
            "async_approval_notification_channels": [],
            "organization_discovery_methods": [],
            "client_metadata": None if stage == "B" else {},
            "jwt_configuration": [
                {"alg": "RS256", "scopes": None if stage == "B" else {}}
            ],
            "signing_keys": signing,
            "encryption_key": encryption,
            "unrelated_nested": {"inner": [False, None]},
        }

    def channels(self, case: str) -> dict[str, str]:
        import contract as c

        return {
            name: "gmi_" + name + "_" + chr(97 + index) * 48
            for index, name in enumerate(c.b2_channel_roles(case))
        }

    def test_inventory_keeps_hazard_matches_and_rejects_other_fields_and_names(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        channels = self.channels("B2H")
        for mutation in ("none", "field", "secret", "filename", "directory"):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder) / "outputs"
                work = root / "work"
                work.mkdir(parents=True, mode=0o700)
                document = self.state("B2H", "B", 41)
                instance = c.mapping(
                    c.sequence(
                        c.mapping(c.sequence(document["resources"])[0])["instances"]
                    )[0]
                )
                values = c.mapping(instance["attributes"])
                if mutation == "field":
                    values["name"] = channels["HE"]
                elif mutation == "secret":
                    values["client_secret"] = channels["G"]
                elif mutation == "filename":
                    write_private(work / (channels["HE"] + ".txt"), b"public bytes")
                elif mutation == "directory":
                    (root / channels["HE"]).mkdir(mode=0o700)
                write_private(work / "terraform.tfstate", c.encode(document))
                scanner = Scanner(channels, collect_locations=True)
                records = scanner.inventory(
                    root,
                    {"work/terraform.tfstate"},
                    Path(folder) / "bundle",
                    b2_checkpoint="B2H_B_08",
                    b2_certificate="public-server",
                )
                self.assertIn("HE", scanner.matches)
                self.assertTrue(
                    any(c.mapping(item)["check"] == "match" for item in records)
                )
                self.assertEqual(
                    scanner.b2_unexpected_inventory_match, mutation != "none"
                )

    def test_b2_snapshot_scans_original_and_copy_and_retains_incomplete_bytes(
        self,
    ) -> None:
        from unittest.mock import patch

        import contract as c
        from artifact_scan import Scanner, copy_checkpoint_outputs
        from isolation import write_private

        for mutation in ("none", "decode", "decode_match", "partial_write", "missing"):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as folder,
            ):
                root = Path(folder)
                live = root / "B2H" / "outputs"
                work = live / "work"
                work.mkdir(parents=True, mode=0o700)
                destination = root / "checkpoints" / "B2H_B_08" / "outputs"
                destination.parent.mkdir(parents=True, mode=0o700)
                original = work / "terraform.tfstate"
                raw = (
                    b'{"version":4,'
                    if mutation == "decode"
                    else b'{"version":4,"value":"'
                    + self.channels("B2H")["G"].encode()
                    + b'"'
                    if mutation == "decode_match"
                    else c.encode(self.state("B2H", "B", 41))
                )
                if mutation != "missing":
                    write_private(original, raw)
                inspected: list[Path] = []

                class ObservedScanner(Scanner):
                    def artifact(
                        self,
                        path: Path,
                        *,
                        json_output: bool = False,
                        wire_json: bool = False,
                        observed_paths: list[Path] = inspected,
                    ) -> c.Record:
                        observed_paths.append(path)
                        return super().artifact(
                            path, json_output=json_output, wire_json=wire_json
                        )

                def write_copy(
                    path: Path,
                    value: bytes,
                    *,
                    producer: str = "worker",
                    selected_mutation: str = mutation,
                    selected_destination: Path = destination,
                ) -> None:
                    if (
                        selected_mutation == "partial_write"
                        and path == selected_destination / "work/terraform.tfstate"
                    ):
                        write_private(path, value[:7], producer=producer)
                        raise OSError("injected copy failure")
                    write_private(path, value, producer=producer)

                scanner = ObservedScanner(self.channels("B2H"), collect_locations=True)
                findings: list[c.JSON] = []
                failures: list[str] = []
                with patch("isolation.write_private", side_effect=write_copy):
                    records, total = copy_checkpoint_outputs(
                        live,
                        destination,
                        root,
                        "B2H_B_08",
                        scanner,
                        root / "bundle",
                        {"work/terraform.tfstate"},
                        b2_case="B2H",
                        b2_certificate="public-server",
                        b2_findings=findings,
                        b2_failures=failures,
                    )
                rows = [
                    c.mapping(item)
                    for item in records
                    if c.mapping(item)["original_path"]
                    == "B2H/outputs/work/terraform.tfstate"
                ]
                self.assertEqual(len(rows), 1)
                record = rows[0]
                copy = destination / "work/terraform.tfstate"
                if mutation == "none":
                    self.assertFalse(failures)
                    self.assertEqual(inspected, [original, copy])
                    self.assertEqual(record["completeness"], "complete")
                    self.assertEqual(record["check"], "match")
                    self.assertEqual(
                        {c.mapping(item)["artifact_ref"] for item in findings},
                        {
                            "B2H/outputs/work/terraform.tfstate",
                            "checkpoints/B2H_B_08/outputs/work/terraform.tfstate",
                        },
                    )
                    self.assertTrue(
                        all(c.mapping(item)["expected"] is True for item in findings)
                    )
                    self.assertEqual(copy.read_bytes(), raw)
                    self.assertEqual(total, len(raw))
                else:
                    self.assertTrue(failures)
                    self.assertEqual(record["completeness"], "incomplete")
                    self.assertEqual(
                        record["check"],
                        "match" if mutation == "decode_match" else "invalid",
                    )
                    if mutation == "decode_match":
                        # G17AD 8.1 keeps the actually inspected original prefix;
                        # the copied bytes have not had their own scan yet.
                        self.assertEqual(inspected, [original])
                        self.assertEqual(len(findings), 1)
                        finding = c.validate_b2_finding(findings[0])
                        self.assertEqual(
                            finding["artifact_ref"],
                            "B2H/outputs/work/terraform.tfstate",
                        )
                        self.assertEqual(finding["artifact_sha256"], c.sha256(raw))
                        self.assertEqual(finding["channel"], "G")
                        self.assertEqual(finding["location"], "|ascii:22|occurrence:0")
                        self.assertEqual(finding["origin"], "unexpected")
                        self.assertIs(finding["expected"], False)
                        self.assertEqual(finding["disposition"], "forbidden_secret")
                    if mutation == "missing":
                        self.assertIs(record["exists"], False)
                        self.assertIsNone(record["sha256"])
                        self.assertIsNone(record["copy_path"])
                        self.assertEqual(total, 0)
                    else:
                        self.assertEqual(original.read_bytes(), raw)
                        self.assertEqual(record["sha256"], c.sha256(raw))
                        expected_copy = raw[:7] if mutation == "partial_write" else raw
                        self.assertEqual(copy.read_bytes(), expected_copy)
                        self.assertEqual(record["copy_sha256"], c.sha256(expected_copy))
                        self.assertEqual(total, len(expected_copy))

    def state(self, case: str, stage: str, serial: int) -> contract.Record:
        import contract as c

        return {
            "version": 4,
            "terraform_version": c.TF_VERSION,
            "serial": serial,
            "lineage": "actual-double-lineage",
            "outputs": {},
            "resources": [
                {
                    "mode": "managed",
                    "type": "auth0_client",
                    "name": "synthetic",
                    "provider": 'provider["registry.terraform.io/auth0/auth0"]',
                    "instances": [
                        {
                            "schema_version": 0,
                            "identity_schema_version": 0,
                            "attributes": self.attributes(case, stage),
                            "sensitive_attributes": [
                                [{"type": "get_attr", "value": "encryption_key"}],
                                [{"type": "get_attr", "value": "signing_keys"}],
                            ],
                            "private": "bnVsbA==",
                        }
                    ],
                }
            ],
            "check_results": None,
        }

    def test_pinned_empty_maps_reject_wrong_stage_missing_or_nonempty(self) -> None:
        import contract as c
        from artifact_scan import b2_attributes

        for case in c.B2_CASES:
            for stage in c.B2_STAGES[case]:
                for field in ("client_metadata", "scopes"):
                    for mutation in ("missing", "wrong_stage", "nonempty", "list"):
                        with self.subTest(
                            case=case, stage=stage, field=field, mutation=mutation
                        ):
                            current = self.attributes(case, stage)
                            owner = (
                                current
                                if field == "client_metadata"
                                else c.mapping(
                                    c.sequence(current["jwt_configuration"])[0]
                                )
                            )
                            if mutation == "missing":
                                del owner[field]
                            elif mutation == "wrong_stage":
                                owner[field] = {} if stage == "B" else None
                            elif mutation == "nonempty":
                                owner[field] = {"extra": "value"}
                            else:
                                owner[field] = []
                            with self.assertRaises(c.Invalid):
                                b2_attributes(
                                    current,
                                    case,
                                    stage,
                                    "public-server",
                                    "public-ca",
                                    self.channels(case),
                                    self.attributes(case, "B"),
                                )

    def test_all_seventeen_state_rows_preserve_non_b2_attributes(self) -> None:
        # Fixed SDK stages include only the two approved empty-map transitions.
        import contract as c
        from artifact_scan import b2_attributes, b2_state_original

        count = 0
        for case in c.B2_CASES:
            baseline = self.state(case, "B", 41)
            baseline_bytes = c.encode(baseline)
            for stage in c.B2_STAGES[case]:
                current = self.state(case, stage, 41 + count)
                current_bytes = c.encode(current)
                self.assertEqual(
                    b2_state_original(
                        current_bytes,
                        case,
                        stage,
                        "public-server",
                        "public-ca",
                        self.channels(case),
                        baseline,
                    ),
                    current,
                )
                self.assertEqual(c.encode(baseline), baseline_bytes)
                attributes = self.attributes(case, stage)
                b2_attributes(
                    attributes,
                    case,
                    stage,
                    "public-server",
                    "public-ca",
                    self.channels(case),
                    self.attributes(case, "B"),
                )
                count += 1
        self.assertEqual(count, 17)

    def test_response_only_fields_never_enter_resource_state_or_schema(self) -> None:
        import contract as c
        from artifact_scan import b2_attributes, b2_schema_document

        for field in ("token_endpoint_auth_method", "client_secret"):
            for case in c.B2_CASES:
                for stage in c.B2_STAGES[case]:
                    for injected in (None, "client_secret_post", "unapproved-value"):
                        with self.subTest(field=field, case=case, stage=stage):
                            attributes = self.attributes(case, stage)
                            attributes[field] = injected
                            with self.assertRaises(c.Invalid):
                                b2_attributes(
                                    attributes,
                                    case,
                                    stage,
                                    "public-server",
                                    "public-ca",
                                    self.channels(case),
                                    None
                                    if stage == "B"
                                    else self.attributes(case, "B"),
                                )
            for kind in ("attributes", "block_types"):
                with self.subTest(field=field, schema_kind=kind):
                    raw = B2PlanTests().schema()
                    client = b2_schema_document(raw)
                    c.mapping(c.mapping(client["block"])[kind])[field] = {
                        "type": "string",
                        "computed": True,
                    }
                    with self.assertRaisesRegex(
                        c.Invalid, "b2_response_only_resource_schema"
                    ):
                        b2_schema_document(raw)

    def test_no_unrelated_drift_or_secret_response_copy_allowance(self) -> None:
        # Non-B2 state drift and API-response copies remain forbidden.
        import contract as c
        from artifact_scan import b2_attributes

        mutations: tuple[tuple[str, c.JSON], ...] = (
            ("client_aliases", None),
            ("client_metadata", None),
            ("jwt_configuration", [{"alg": "RS256", "scopes": None}]),
            ("unrelated_nested", {"inner": [False, {}]}),
            ("unexpected", None),
            ("client_id", "different-client"),
            ("is_first_party", 1),
            ("client_secret", "gmi_G_" + "b" * 48),
            ("encryption_key", {"cert": "public-server"}),
            ("signing_keys", [{"cert": "public-server", "other": "extra"}]),
        )
        baseline = self.attributes("B2C", "B")
        for key, value in mutations:
            with self.subTest(field=key):
                current = self.attributes("B2C", "N")
                current[key] = value
                with self.assertRaises(c.Invalid):
                    b2_attributes(
                        current,
                        "B2C",
                        "N",
                        "public-server",
                        "public-ca",
                        self.channels("B2C"),
                        baseline,
                    )
        for absent in ("signing_keys", "encryption_key", "unrelated_nested"):
            current = self.attributes("B2C", "N")
            del current[absent]
            with self.assertRaises(c.Invalid):
                b2_attributes(
                    current,
                    "B2C",
                    "N",
                    "public-server",
                    "public-ca",
                    self.channels("B2C"),
                    baseline,
                )

    def test_fixed_statefile_identity_schema_version_is_required_zero_without_identity(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_state_structure

        valid = self.state("B2M", "B", 1)
        self.assertEqual(b2_state_structure(c.encode(valid)), valid)
        # Terraform 87488977 version4.go has no omitempty on either version or
        # check_results; the pinned client has no resource identity schema.
        for mutation in (
            "missing",
            "boolean",
            "float",
            "nonzero",
            "identity",
            "missing_checks",
        ):
            with self.subTest(mutation=mutation):
                value = c.mapping(c.strict_json(c.encode(valid)))
                instance = c.mapping(
                    c.sequence(
                        c.mapping(c.sequence(value["resources"])[0])["instances"]
                    )[0]
                )
                if mutation == "missing":
                    del instance["identity_schema_version"]
                elif mutation == "identity":
                    instance["identity"] = {}
                elif mutation == "missing_checks":
                    del value["check_results"]
                else:
                    instance["identity_schema_version"] = {
                        "boolean": False,
                        "float": 0.0,
                        "nonzero": 1,
                    }[mutation]
                with self.assertRaises(c.Invalid):
                    b2_state_structure(c.encode(value))

    def test_raw_state_identity_private_and_sensitive_metadata_are_bound(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_state_original

        for mutation in (
            "provider",
            "resource",
            "instance",
            "private",
            "sensitive",
            "deposed",
            "dependencies",
            "schema",
            "serial",
            "lineage",
            "output",
        ):
            with self.subTest(mutation=mutation):
                baseline = self.state("B2S", "B", 41)
                current = self.state("B2S", "N", 42)
                resources = c.sequence(current["resources"])
                resource = c.mapping(resources[0])
                instances = c.sequence(resource["instances"])
                instance = c.mapping(instances[0])
                if mutation == "provider":
                    resource["provider"] = 'provider["example.invalid/other/other"]'
                elif mutation == "resource":
                    resources.append(c.strict_json(c.encode(resource)))
                elif mutation == "instance":
                    instances.append(c.strict_json(c.encode(instance)))
                elif mutation == "private":
                    instance["private"] = "e30="
                elif mutation == "sensitive":
                    instance["sensitive_attributes"] = [
                        {"type": "get_attr", "value": "id"}
                    ]
                elif mutation == "deposed":
                    instance["deposed"] = "dead"
                elif mutation == "dependencies":
                    instance["dependencies"] = ["auth0_client.other"]
                elif mutation == "schema":
                    instance["schema_version"] = 1
                elif mutation == "serial":
                    current["serial"] = True
                elif mutation == "lineage":
                    current["lineage"] = ""
                else:
                    current["outputs"] = {"leak": {"value": "unexpected"}}
                with self.assertRaises(c.Invalid):
                    b2_state_original(
                        c.encode(current),
                        "B2S",
                        "N",
                        "public-server",
                        "public-ca",
                        self.channels("B2S"),
                        baseline,
                    )

    def test_state_transition_binds_each_backup_and_read_command(self) -> None:
        import contract as c
        from artifact_scan import b2_state_transition

        before = c.encode(self.state("B2S", "B", 41))
        hazardous = c.encode(self.state("B2S", "N", 42))
        cleared = c.encode(self.state("B2S", "R", 43))
        b2_state_transition(None, before, None, None, "apply")
        b2_state_transition(before, hazardous, None, before, "apply")
        b2_state_transition(hazardous, cleared, before, hazardous, "apply")
        b2_state_transition(cleared, cleared, hazardous, hazardous, "apply")
        for command in (
            "version",
            "fmt",
            "init",
            "validate",
            "schema",
            "plan",
            "show_plan",
            "show_state",
            "output",
        ):
            b2_state_transition(cleared, cleared, hazardous, hazardous, command)
            with self.assertRaises(c.Invalid):
                b2_state_transition(hazardous, cleared, before, hazardous, command)
        failures: tuple[
            tuple[bytes | None, bytes | None, bytes | None, bytes | None], ...
        ] = (
            (None, before, None, before),
            (before, hazardous, None, None),
            (hazardous, cleared, before, before),
            (cleared, cleared, hazardous, None),
            (before, None, None, None),
        )
        for values in failures:
            with self.assertRaises(c.Invalid):
                b2_state_transition(*values, "apply")
        for serial, lineage in (
            (41, "actual-double-lineage"),
            (44, "actual-double-lineage"),
            (42, "different-lineage"),
            (True, "actual-double-lineage"),
        ):
            wrong = self.state("B2S", "N", 42)
            wrong["serial"], wrong["lineage"] = serial, lineage
            with self.assertRaises(c.Invalid):
                b2_state_transition(before, c.encode(wrong), None, before, "apply")
        serial_only = self.state("B2S", "B", 42)
        with self.assertRaises(c.Invalid):
            b2_state_transition(before, c.encode(serial_only), None, before, "apply")

    def test_live_state_binding_reads_current_backup_and_observed_absence(self) -> None:
        import contract as c
        from artifact_scan import b2_live_state_binding
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            outputs = Path(folder) / "outputs"
            work = outputs / "work"
            work.mkdir(parents=True, mode=0o700)
            absent_service: c.Record = {
                "exists": False,
                "revision": 0,
                "method": None,
                "secret_channel": None,
                "state_sha256": None,
                "effect_refs": [],
            }
            created_service: c.Record = {
                "exists": True,
                "revision": 1,
                "method": "client_secret_post",
                "secret_channel": "G",
                "state_sha256": "9" * 64,
                "effect_refs": ["effect-1"],
            }
            absent = b2_live_state_binding(
                outputs,
                "B2S",
                "B2S0",
                None,
                absent_service,
            )
            self.assertIsNone(absent["state_sha256"])
            self.assertIsNone(absent["backup_sha256"])
            self.assertEqual(absent["service_revision"], 0)
            baseline = self.state("B2S", "B", 41)
            before = c.encode(baseline)
            after = c.encode(self.state("B2S", "N", 42))
            write_private(work / "terraform.tfstate", after)
            write_private(work / "terraform.tfstate.backup", before)
            binding = b2_live_state_binding(
                outputs,
                "B2S",
                "B2S_N_03",
                "N",
                created_service,
            )
            self.assertEqual(binding["state_sha256"], c.sha256(after))
            self.assertEqual(binding["backup_sha256"], c.sha256(before))
            self.assertEqual(binding["lineage"], "actual-double-lineage")
            self.assertEqual(binding["serial"], 42)
            self.assertEqual(binding["signing_value"], "hazard")
            self.assertEqual(binding["encryption_value"], "empty")
            self.assertEqual(
                binding["checkpoint_ref"], "checkpoints/B2S_N_03/manifest.json"
            )
            with self.assertRaises(c.Invalid):
                b2_live_state_binding(
                    outputs,
                    "B2S",
                    "B2S0",
                    None,
                    absent_service,
                )

    def test_actual_state_binding_retains_complete_missing_or_unexpected_hazards(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_live_state_binding, b2_state_original
        from isolation import write_private

        service: c.Record = {
            "exists": True,
            "revision": 1,
            "method": "client_secret_post",
            "secret_channel": "G",
            "state_sha256": "9" * 64,
            "effect_refs": ["effect-1"],
        }
        for case, expected_stage, actual_stage, signing, encryption in (
            ("B2S", "N", "B", "public", "empty"),
            ("B2S", "N", "R", "empty", "empty"),
            ("B2H", "N", "E", "public", "empty"),
            ("B2H", "E", "N", "public", "configured_hazard"),
        ):
            with (
                self.subTest(case=case, expected=expected_stage, actual=actual_stage),
                tempfile.TemporaryDirectory() as folder,
            ):
                outputs = Path(folder) / "outputs"
                work = outputs / "work"
                work.mkdir(parents=True, mode=0o700)
                raw = c.encode(self.state(case, actual_stage, 42))
                write_private(work / "terraform.tfstate", raw)
                binding = b2_live_state_binding(
                    outputs,
                    case,
                    case + "_" + expected_stage + "_03",
                    expected_stage,
                    service,
                )
                self.assertEqual(binding["state_sha256"], c.sha256(raw))
                self.assertEqual(binding["signing_value"], signing)
                self.assertEqual(binding["encryption_value"], encryption)
                self.assertIsNone(binding["backup_ref"])
                with self.assertRaises(c.Invalid):
                    b2_state_original(
                        raw,
                        case,
                        expected_stage,
                        "public-server",
                        "public-ca",
                        self.channels(case),
                        self.state(case, "B", 41),
                    )

    def test_live_state_rejects_wrong_owner_shape_generation_and_missing_file(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_live_state_binding
        from isolation import write_private

        service: c.Record = {
            "exists": True,
            "revision": 1,
            "method": "client_secret_post",
            "secret_channel": "G",
            "state_sha256": "9" * 64,
            "effect_refs": ["effect-1"],
        }
        for mutation in (
            "missing",
            "directory",
            "mode",
            "hardlink",
            "malformed",
            "wrong_lineage",
            "same_serial",
            "future_serial",
        ):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as folder,
            ):
                outputs = Path(folder) / "outputs"
                work = outputs / "work"
                work.mkdir(parents=True, mode=0o700)
                current = work / "terraform.tfstate"
                if mutation == "directory":
                    current.mkdir(mode=0o700)
                elif mutation != "missing":
                    write_private(current, c.encode(self.state("B2S", "N", 42)))
                if mutation == "mode":
                    current.chmod(0o644)
                elif mutation == "hardlink":
                    (work / "unexpected-copy").hardlink_to(current)
                elif mutation == "malformed":
                    current.write_bytes(b"{")
                previous = self.state("B2S", "B", 41)
                if mutation == "wrong_lineage":
                    previous["lineage"] = "foreign-lineage"
                elif mutation in ("same_serial", "future_serial"):
                    previous["serial"] = 42 if mutation == "same_serial" else 43
                write_private(work / "terraform.tfstate.backup", c.encode(previous))
                with self.assertRaises(c.Invalid):
                    b2_live_state_binding(
                        outputs,
                        "B2S",
                        "B2S_N_03",
                        "N",
                        service,
                    )


class B2PlanTests(unittest.TestCase):
    """Independent serialized configuration and read-plan doubles."""

    def schema(self) -> contract.Record:
        import contract as c

        attributes: c.Record = {
            name: {"optional": True}
            for name in B2StateTests().attributes("B2M", "B")
            if name != "jwt_configuration"
        }
        attributes.update(
            {
                "id": {"type": "string", "computed": True},
                "client_id": {"type": "string", "computed": True},
                "signing_keys": {
                    "type": ["list", ["map", "string"]],
                    "computed": True,
                    "sensitive": True,
                },
                "encryption_key": {"type": ["map", "string"], "optional": True},
                "client_metadata": {"type": ["map", "string"], "optional": True},
            }
        )
        return {
            "format_version": "1.0",
            "provider_schemas": {
                c.PROVIDER: {
                    "resource_schemas": {
                        "auth0_client": {
                            "version": 0,
                            "block": {
                                "attributes": attributes,
                                "block_types": {
                                    "jwt_configuration": {
                                        "nesting_mode": "list",
                                        "block": {
                                            "attributes": {
                                                "alg": {"type": "string"},
                                                "scopes": {"type": ["map", "string"]},
                                            }
                                        },
                                    },
                                },
                            },
                        }
                    },
                }
            },
        }

    def bootstrap(self, case: str) -> contract.Record:
        import contract as c
        from synthetic_api import b2_configuration

        values = B2StateTests().attributes(case, "B")
        for name in ("id", "client_id", "signing_keys"):
            del values[name]
        identity: c.Record = {
            "address": "auth0_client.synthetic",
            "mode": "managed",
            "type": "auth0_client",
            "name": "synthetic",
            "provider_name": c.PROVIDER,
        }
        sensitive: c.Record = {"signing_keys": True, "encryption_key": True}
        return {
            "format_version": "1.2",
            "terraform_version": c.TF_VERSION,
            "applyable": True,
            "complete": True,
            "errored": False,
            "variables": {
                "domain": {"value": "127.0.0.1:12345"},
                "b2_encryption_config": {
                    "value": b2_configuration(
                        case, "public-ca", B2StateTests().channels(case)
                    )
                },
            },
            "planned_values": {
                "root_module": {
                    "resources": [
                        {
                            **identity,
                            "schema_version": 0,
                            "values": values,
                            "sensitive_values": sensitive,
                        }
                    ]
                }
            },
            "resource_changes": [
                {
                    **identity,
                    "change": {
                        "actions": ["create"],
                        "before": None,
                        "after": values,
                        "after_unknown": {
                            "id": True,
                            "client_id": True,
                            "signing_keys": True,
                        },
                        "before_sensitive": False,
                        "after_sensitive": sensitive,
                    },
                }
            ],
            "configuration": self.configuration(),
        }

    def test_pinned_computed_block_bootstrap_fixture(self) -> None:
        # Provider 573bb764 resource.go:1439-1467; SDK v2.40.1 core_schema.go.
        import contract as c
        from artifact_scan import b2_bootstrap_plan_document, b2_schema_document

        document = self.bootstrap("B2M")
        schema = b2_schema_document(self.schema())
        blocks = c.mapping(c.mapping(schema["block"])["block_types"])
        blocks["default_organization"] = {
            "nesting_mode": "list",
            "max_items": 1,
            "block": {
                "attributes": {
                    "disable": {"type": "bool", "optional": True, "computed": True},
                    "flows": {
                        "type": ["list", "string"],
                        "optional": True,
                        "computed": True,
                    },
                    "organization_id": {
                        "type": "string",
                        "optional": True,
                        "computed": True,
                    },
                }
            },
        }
        detail = c.mapping(
            c.mapping(c.sequence(document["resource_changes"])[0])["change"]
        )
        c.mapping(detail["after_unknown"])["default_organization"] = True
        resource = b2_bootstrap_plan_document(
            document,
            "B2M",
            "public-ca",
            B2StateTests().channels("B2M"),
            "127.0.0.1:12345",
            schema,
        )
        self.assertNotIn("default_organization", c.mapping(resource["values"]))

    def test_computed_block_admission_boundaries(self) -> None:
        # Exact parent flags come from pinned resource.go; these structural
        # doubles isolate whole-block admission, not the full provider schema.
        import contract as c
        from artifact_scan import b2_bootstrap_plan_document, b2_schema_document

        names = (
            "default_organization",
            "express_configuration",
            "mobile",
            "my_organization_configuration",
            "native_social_login",
            "refresh_token",
        )
        mutations = (
            "valid",
            "known_null",
            "known_list",
            "max_missing",
            "max_two",
            "max_bool",
            "min_one",
            "min_bool",
            "set",
            "missing_schema",
            "undeclared",
            "uncomputed_block",
            "configured_jwt",
            "configured_encryption",
            "nested_block",
            "bad_mask",
        )
        for name in names:
            for mutation in mutations:
                with self.subTest(block=name, mutation=mutation):
                    document = self.bootstrap("B2M")
                    schema = b2_schema_document(self.schema())
                    blocks = c.mapping(c.mapping(schema["block"])["block_types"])
                    definition: c.Record = {
                        "nesting_mode": "list",
                        "max_items": 1,
                        "block": {"attributes": {}},
                    }
                    if name == "refresh_token":
                        # Parent is computed although these two children are
                        # required, not computed (resource.go:514-540).
                        c.mapping(definition["block"])["attributes"] = {
                            "expiration_type": {"type": "string", "required": True},
                            "rotation_type": {"type": "string", "required": True},
                        }
                    blocks[name] = definition
                    detail = c.mapping(
                        c.mapping(c.sequence(document["resource_changes"])[0])["change"]
                    )
                    unknown = c.mapping(detail["after_unknown"])
                    unknown[name] = True
                    values = c.mapping(detail["after"])
                    if mutation == "known_null":
                        values[name] = None
                    elif mutation == "known_list":
                        values[name] = []
                    elif mutation == "max_missing":
                        del definition["max_items"]
                    elif mutation == "max_two":
                        definition["max_items"] = 2
                    elif mutation == "max_bool":
                        definition["max_items"] = True
                    elif mutation == "min_one":
                        definition["min_items"] = 1
                    elif mutation == "min_bool":
                        definition["min_items"] = False
                    elif mutation == "set":
                        definition["nesting_mode"] = "set"
                    elif mutation == "missing_schema":
                        del blocks[name]
                    elif mutation in ("undeclared", "uncomputed_block"):
                        other = (
                            "invented_block"
                            if mutation == "undeclared"
                            else "token_exchange"
                        )
                        blocks[other] = blocks.pop(name)
                        unknown[other] = unknown.pop(name)
                    elif mutation == "configured_jwt":
                        unknown["jwt_configuration"] = True
                    elif mutation == "configured_encryption":
                        unknown["encryption_key"] = True
                    elif mutation == "nested_block":
                        unknown[name] = [{"invented_block": True}]
                    elif mutation == "bad_mask":
                        unknown[name] = 1

                    def admit(
                        selected: c.Record, selected_schema: c.Record
                    ) -> c.Record:
                        return b2_bootstrap_plan_document(
                            selected,
                            "B2M",
                            "public-ca",
                            B2StateTests().channels("B2M"),
                            "127.0.0.1:12345",
                            selected_schema,
                        )

                    if mutation == "valid":
                        self.assertNotIn(
                            name, c.mapping(admit(document, schema)["values"])
                        )
                    else:
                        with self.assertRaises(c.Invalid):
                            admit(document, schema)

    def test_pinned_sdk_empty_maps_bootstrap_fixture(self) -> None:
        # Stage-specific empty maps remain independent of computed blocks.
        import contract as c
        from artifact_scan import b2_bootstrap_plan_document, b2_schema_document

        document = self.bootstrap("B2M")
        resource = c.mapping(
            c.sequence(
                c.mapping(c.mapping(document["planned_values"])["root_module"])[
                    "resources"
                ]
            )[0]
        )
        values = c.mapping(resource["values"])
        values["client_metadata"] = None
        c.mapping(c.sequence(values["jwt_configuration"])[0])["scopes"] = None
        actual = b2_bootstrap_plan_document(
            document,
            "B2M",
            "public-ca",
            B2StateTests().channels("B2M"),
            "127.0.0.1:12345",
            b2_schema_document(self.schema()),
        )
        self.assertEqual(actual, resource)

    def test_native_schema_semantics_and_all_five_bootstrap_configurations(
        self,
    ) -> None:
        # Configuration remains literal empty maps; B values follow the SDK.
        import contract as c
        from artifact_scan import b2_bootstrap_plan_document, b2_schema_document

        schema = b2_schema_document(self.schema())
        for case in c.B2_CASES:
            document = self.bootstrap(case)
            resource = b2_bootstrap_plan_document(
                c.strict_json(c.encode(document)),
                case,
                "public-ca",
                B2StateTests().channels(case),
                "127.0.0.1:12345",
                schema,
            )
            self.assertEqual(resource["address"], "auth0_client.synthetic")
        for field, key, bad in (
            ("signing_keys", "computed", False),
            ("signing_keys", "sensitive", False),
            ("signing_keys", "write_only", True),
            ("signing_keys", "optional", True),
            ("signing_keys", "type", ["list", "string"]),
            ("encryption_key", "computed", True),
            ("encryption_key", "sensitive", True),
            ("encryption_key", "optional", False),
            ("encryption_key", "write_only", True),
            ("encryption_key", "type", "string"),
        ):
            with self.subTest(field=field, key=key):
                wrong = self.schema()
                client = c.mapping(
                    c.mapping(
                        c.mapping(c.mapping(wrong["provider_schemas"])[c.PROVIDER])[
                            "resource_schemas"
                        ]
                    )["auth0_client"]
                )
                attrs = c.mapping(c.mapping(client["block"])["attributes"])
                c.mapping(attrs[field])[key] = cast(c.JSON, bad)
                with self.assertRaises(c.Invalid):
                    b2_schema_document(wrong)

    def test_bootstrap_rejects_scope_value_action_and_unknown_mask_substitution(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_bootstrap_plan_document, b2_schema_document

        schema = b2_schema_document(self.schema())
        for mutation in (
            "prior",
            "output",
            "resource",
            "module",
            "action",
            "import",
            "missing_config",
            "variable",
            "known_id",
            "unknown_config",
            "nested_unknown",
            "mask_type",
            "after",
            "schema_bool",
            "envelope",
        ):
            with self.subTest(mutation=mutation):
                document = c.mapping(c.strict_json(c.encode(self.bootstrap("B2H"))))
                planned = c.mapping(document["planned_values"])
                root = c.mapping(planned["root_module"])
                resource = c.mapping(c.sequence(root["resources"])[0])
                values = c.mapping(resource["values"])
                change = c.mapping(c.sequence(document["resource_changes"])[0])
                detail = c.mapping(change["change"])
                unknown = c.mapping(detail["after_unknown"])
                if mutation == "prior":
                    document["prior_state"] = {"values": {}}
                elif mutation == "output":
                    planned["outputs"] = {"unexpected": {"value": "public"}}
                elif mutation == "resource":
                    c.sequence(root["resources"]).append(dict(resource))
                elif mutation == "module":
                    root["child_modules"] = [{"resources": []}]
                elif mutation == "action":
                    detail["actions"] = ["update"]
                elif mutation == "import":
                    detail["importing"] = {"id": "gmi-synthetic-client"}
                elif mutation == "missing_config":
                    del values["encryption_key"]
                    del c.mapping(detail["after"])["encryption_key"]
                elif mutation == "variable":
                    c.mapping(document["variables"])["b2_encryption_config"] = {
                        "value": {}
                    }
                elif mutation == "known_id":
                    values["id"] = "gmi-synthetic-client"
                    c.mapping(detail["after"])["id"] = "gmi-synthetic-client"
                elif mutation == "unknown_config":
                    unknown["encryption_key"] = {"cert": True}
                elif mutation == "nested_unknown":
                    unknown["jwt_configuration"] = [{"alg": True}]
                elif mutation == "mask_type":
                    unknown["jwt_configuration"] = "unknown"
                elif mutation == "after":
                    c.mapping(detail["after"])["name"] = "wrong-client"
                elif mutation == "schema_bool":
                    resource["schema_version"] = False
                else:
                    document["unexpected_root"] = {}
                with self.assertRaises(c.Invalid):
                    b2_bootstrap_plan_document(
                        document,
                        "B2H",
                        "public-ca",
                        B2StateTests().channels("B2H"),
                        "127.0.0.1:12345",
                        schema,
                    )

    def test_saved_apply_requires_originals_two_seals_and_single_consumption(
        self,
    ) -> None:
        from test_contract import B2CheckpointTests

        import contract as c
        from artifact_scan import bind_saved_b2_apply
        from isolation import write_private

        with tempfile.TemporaryDirectory() as folder:
            outputs = Path(folder) / "outputs"
            work = outputs / "work"
            capture = outputs / "capture" / "B"
            work.mkdir(parents=True, mode=0o700)
            capture.mkdir(parents=True, mode=0o700)
            command = c.b2_command("B2H_B_08")
            path = work / command.arguments[-1]
            plan_bytes, show_bytes = (
                b"original saved binary double",
                b'{"original":true}',
            )
            write_private(path, plan_bytes)
            write_private(capture / "show_plan.stdout", show_bytes)
            checkpoint = B2CheckpointTests().checkpoint("B2H_B_08")
            binding = c.mapping(checkpoint["input_binding"])
            state = c.mapping(checkpoint["starting_state"])
            service = c.mapping(checkpoint["service_before"])
            plan_ref = "checkpoints/B2H_B_06/manifest.json"
            show_ref = "checkpoints/B2H_B_07/manifest.json"
            seals = {plan_ref: "8" * 64, show_ref: "9" * 64}
            original: c.Record = {
                "path": path.name,
                "sha256": c.sha256(plan_bytes),
                "bytes": len(plan_bytes),
                "state": {**state, "checkpoint_ref": plan_ref},
                "input_binding": {
                    **binding,
                    "regular_inputs_manifest_sha256": "a" * 64,
                },
                "service": service,
                "consumed": False,
                "plan_checkpoint_ref": plan_ref,
                "show_checkpoint_ref": show_ref,
                "show_sha256": c.sha256(show_bytes),
            }
            for mutation in (
                "missing_plan_seal",
                "missing_show_seal",
                "bad_seal",
                "plan_ref",
                "show_ref",
                "show_hash",
                "plan_hash",
                "plan_size",
                "path",
                "state",
                "input",
                "service",
                "consumed",
                "extra",
                "command",
            ):
                with self.subTest(mutation=mutation):
                    value = c.mapping(c.strict_json(c.encode(original)))
                    current_seals = dict(seals)
                    selected_command = command.checkpoint
                    if mutation == "missing_plan_seal":
                        del current_seals[plan_ref]
                    elif mutation == "missing_show_seal":
                        del current_seals[show_ref]
                    elif mutation == "bad_seal":
                        current_seals[show_ref] = "invalid"
                    elif mutation == "plan_ref":
                        value["plan_checkpoint_ref"] = (
                            "checkpoints/B2H_B_05/manifest.json"
                        )
                    elif mutation == "show_ref":
                        value["show_checkpoint_ref"] = plan_ref
                    elif mutation == "show_hash":
                        value["show_sha256"] = "0" * 64
                    elif mutation == "plan_hash":
                        value["sha256"] = "0" * 64
                    elif mutation == "plan_size":
                        value["bytes"] = len(plan_bytes) + 1
                    elif mutation == "path":
                        value["path"] = "other.tfplan"
                    elif mutation == "state":
                        c.mapping(value["state"])["checkpoint_ref"] = (
                            "checkpoints/B2S0/manifest.json"
                        )
                    elif mutation == "input":
                        c.mapping(value["input_binding"])["configuration_sha256"] = (
                            "f" * 64
                        )
                    elif mutation == "service":
                        c.mapping(value["service"])["revision"] = 1
                    elif mutation == "consumed":
                        value["consumed"] = True
                    elif mutation == "extra":
                        value["unapproved"] = True
                    else:
                        selected_command = "B2H_B_07"
                    with self.assertRaises(c.Invalid):
                        bind_saved_b2_apply(
                            path,
                            value,
                            binding,
                            state,
                            service,
                            selected_command,
                            current_seals,
                        )
                    self.assertEqual(value["consumed"], mutation == "consumed")
            consumed = c.mapping(c.strict_json(c.encode(original)))
            self.assertIs(
                bind_saved_b2_apply(
                    path,
                    consumed,
                    binding,
                    state,
                    service,
                    command.checkpoint,
                    seals,
                ),
                consumed,
            )
            self.assertIs(consumed["consumed"], True)
            with self.assertRaisesRegex(
                c.Invalid, "b2_saved_plan_identity_consumption"
            ):
                bind_saved_b2_apply(
                    path,
                    consumed,
                    binding,
                    state,
                    service,
                    command.checkpoint,
                    seals,
                )
            fresh = c.mapping(c.strict_json(c.encode(original)))
            (capture / "show_plan.stdout").write_bytes(b"changed")
            with self.assertRaisesRegex(c.Invalid, "snapshot_copy_changed"):
                bind_saved_b2_apply(
                    path,
                    fresh,
                    binding,
                    state,
                    service,
                    command.checkpoint,
                    seals,
                )
            self.assertIs(fresh["consumed"], False)

    def configuration(self) -> contract.Record:
        import contract as c

        expressions: c.Record = {
            "name": {"constant_value": "gmi-synthetic-client"},
            "app_type": {"constant_value": "regular_web"},
            "is_first_party": {"constant_value": True},
            "oidc_conformant": {"constant_value": True},
            "grant_types": {"constant_value": ["authorization_code"]},
            "client_aliases": {"constant_value": []},
            "allowed_logout_urls": {"constant_value": []},
            "allowed_origins": {"constant_value": []},
            "allowed_clients": {"constant_value": []},
            "web_origins": {"constant_value": []},
            "async_approval_notification_channels": {"constant_value": []},
            "organization_discovery_methods": {"constant_value": []},
            "client_metadata": {"constant_value": {}},
            "encryption_key": {"references": ["var.b2_encryption_config"]},
            "jwt_configuration": [
                {
                    "alg": {"constant_value": "RS256"},
                    "scopes": {"constant_value": {}},
                }
            ],
        }
        return {
            "provider_config": {
                "auth0": {
                    "name": "auth0",
                    "full_name": "registry.terraform.io/auth0/auth0",
                    "version_constraint": "1.56.0",
                    "expressions": {
                        "domain": {"references": ["var.domain"]},
                        "api_token": {"references": ["var.provisioning_token"]},
                        "debug": {"constant_value": False},
                        "cli_login": {"constant_value": False},
                        "dynamic_credentials": {"constant_value": False},
                    },
                }
            },
            "root_module": {
                "variables": {
                    "domain": {},
                    "provisioning_token": {"sensitive": True},
                    "b2_encryption_config": {"default": None, "sensitive": True},
                },
                "resources": [
                    {
                        "address": "auth0_client.synthetic",
                        "mode": "managed",
                        "type": "auth0_client",
                        "name": "synthetic",
                        "provider_config_key": "auth0",
                        "schema_version": 0,
                        "expressions": expressions,
                    }
                ],
            },
        }

    def plan(self, case: str, stage: str) -> tuple[contract.Record, contract.Record]:
        import contract as c
        from synthetic_api import b2_configuration

        fixture = B2StateTests()
        previous_stage = c.B2_STAGES[case][c.B2_STAGES[case].index(stage) - 1]
        identity: c.Record = {
            "address": "auth0_client.synthetic",
            "mode": "managed",
            "type": "auth0_client",
            "name": "synthetic",
            "provider_name": "registry.terraform.io/auth0/auth0",
        }
        before: c.Record = {
            **identity,
            "schema_version": 0,
            "values": fixture.attributes(case, previous_stage),
            "sensitive_values": {
                "signing_keys": True,
                "jwt_configuration": [{} if previous_stage == "B" else {"scopes": {}}],
                **({} if previous_stage == "B" else {"client_metadata": {}}),
            },
        }
        after = c.mapping(c.strict_json(c.encode(before)))
        after["values"] = fixture.attributes(case, stage)
        after["sensitive_values"] = {
            "signing_keys": True,
            "jwt_configuration": [{"scopes": {}}],
            "client_metadata": {},
        }
        drift: list[c.JSON] = []
        if c.encode(before["values"]) != c.encode(after["values"]):
            drift.append(
                {
                    **identity,
                    "change": {
                        "actions": ["update"],
                        "before": before["values"],
                        "after": after["values"],
                        "after_unknown": {},
                        "before_sensitive": before["sensitive_values"],
                        "after_sensitive": after["sensitive_values"],
                    },
                }
            )
        planned: c.Record = {"root_module": {}}
        changes: list[c.JSON] = []
        if stage == "N":
            planned["root_module"] = {"resources": [after]}
            changes.append(
                {
                    **identity,
                    "change": {
                        "actions": ["no-op"],
                        "before": after["values"],
                        "after": after["values"],
                        "after_unknown": {},
                        "before_sensitive": after["sensitive_values"],
                        "after_sensitive": after["sensitive_values"],
                    },
                }
            )
        return {
            "format_version": "1.2",
            "terraform_version": c.TF_VERSION,
            "complete": True,
            "errored": False,
            "applyable": bool(drift),
            "variables": {
                "domain": {"value": "127.0.0.1:12345"},
                "b2_encryption_config": {
                    "value": b2_configuration(case, "public-ca", fixture.channels(case))
                },
            },
            "prior_state": {
                "format_version": "1.0",
                "terraform_version": c.TF_VERSION,
                "values": {"root_module": {"resources": [after]}},
            },
            "planned_values": planned,
            "resource_changes": changes,
            "resource_drift": drift,
            "configuration": self.configuration(),
        }, before

    def test_b2p_explicit_empty_refresh_has_exact_null_to_empty_drift(self) -> None:
        # Provider 573bb764 flattenClient sets only a present empty encryption map;
        # SDK v2.40.1 setMap writes its explicit zero count. Terraform v1.15.9
        # plan.go returns detailed exit 2 for this nonempty refresh-only plan.
        import contract as c
        from artifact_scan import b2_read_plan_document

        fixture = B2StateTests()
        plan, before = self.plan("B2P", "E")
        drift = c.mapping(c.sequence(plan["resource_drift"])[0])
        detail = c.mapping(drift["change"])
        self.assertIs(c.mapping(detail["before"])["encryption_key"], None)
        self.assertEqual(c.mapping(detail["after"])["encryption_key"], {})
        self.assertEqual(
            c.mapping(detail["after"]),
            {**c.mapping(detail["before"]), "encryption_key": {}},
        )
        result = b2_read_plan_document(
            c.strict_json(c.encode(plan)),
            "B2P",
            "E",
            "public-server",
            "public-ca",
            fixture.channels("B2P"),
            before,
            fixture.attributes("B2P", "B"),
            "127.0.0.1:12345",
        )
        self.assertEqual(c.mapping(result["values"])["encryption_key"], {})
        self.assertEqual(c.b2_command("B2P_E_01").expected_exit, 2)

    def test_b2p_empty_map_rejects_wrong_stage_and_unbound_drift(self) -> None:
        import contract as c
        from artifact_scan import b2_attributes, b2_read_plan_document

        fixture = B2StateTests()
        wrong_values: tuple[c.JSON, ...] = (
            None,
            {},
            {"cert": "unexpected"},
            [],
            False,
            "",
        )
        for stage in ("B", "N", "R", "E"):
            for wrong in wrong_values:
                if c.encode(wrong) == c.encode({} if stage == "E" else None):
                    continue
                with self.subTest(stage=stage, wrong=wrong):
                    attributes = fixture.attributes("B2P", stage)
                    attributes["encryption_key"] = wrong
                    with self.assertRaisesRegex(c.Invalid, "b2_encryption_field_value"):
                        b2_attributes(
                            attributes,
                            "B2P",
                            stage,
                            "public-server",
                            "public-ca",
                            fixture.channels("B2P"),
                            fixture.attributes("B2P", "B"),
                        )
        for mutation in (
            "previous_empty",
            "current_null",
            "missing_drift",
            "reverse_drift",
            "extra_drift",
            "unrelated_attribute",
            "sensitive_true",
        ):
            with self.subTest(mutation=mutation):
                plan, before = self.plan("B2P", "E")
                drift = c.sequence(plan["resource_drift"])
                detail = c.mapping(c.mapping(drift[0])["change"])
                prior = c.mapping(
                    c.sequence(
                        c.mapping(
                            c.mapping(c.mapping(plan["prior_state"])["values"])[
                                "root_module"
                            ]
                        )["resources"]
                    )[0]
                )
                if mutation == "previous_empty":
                    c.mapping(before["values"])["encryption_key"] = {}
                elif mutation == "current_null":
                    c.mapping(prior["values"])["encryption_key"] = None
                elif mutation == "missing_drift":
                    plan["resource_drift"] = []
                elif mutation == "reverse_drift":
                    detail["before"], detail["after"] = (
                        detail["after"],
                        detail["before"],
                    )
                elif mutation == "extra_drift":
                    drift.append(c.strict_json(c.encode(drift[0])))
                elif mutation == "unrelated_attribute":
                    c.mapping(prior["values"])["app_type"] = "native"
                else:
                    c.mapping(prior["sensitive_values"])["client_metadata"] = True
                with self.assertRaises(c.Invalid):
                    b2_read_plan_document(
                        plan,
                        "B2P",
                        "E",
                        "public-server",
                        "public-ca",
                        fixture.channels("B2P"),
                        before,
                        fixture.attributes("B2P", "B"),
                        "127.0.0.1:12345",
                    )

    def test_empty_map_sensitivity_transition_is_exact_and_public(self) -> None:
        import contract as c
        from artifact_scan import b2_read_plan_document

        fixture = B2StateTests()
        for field in ("client_metadata", "scopes"):
            for mutation in (
                "before_empty",
                "after_missing",
                "after_true",
                "after_extra",
            ):
                with self.subTest(field=field, mutation=mutation):
                    plan, before = self.plan("B2C", "N")
                    after = c.mapping(
                        c.sequence(
                            c.mapping(
                                c.mapping(c.mapping(plan["prior_state"])["values"])[
                                    "root_module"
                                ]
                            )["resources"]
                        )[0]
                    )
                    before_mask = c.mapping(before["sensitive_values"])
                    after_mask = c.mapping(after["sensitive_values"])
                    if field == "scopes":
                        before_mask = c.mapping(
                            c.sequence(before_mask["jwt_configuration"])[0]
                        )
                        after_mask = c.mapping(
                            c.sequence(after_mask["jwt_configuration"])[0]
                        )
                    if mutation == "before_empty":
                        before_mask[field] = {}
                    elif mutation == "after_missing":
                        del after_mask[field]
                    elif mutation == "after_true":
                        after_mask[field] = True
                    else:
                        after_mask[field] = {"unexpected": False}
                    with self.assertRaisesRegex(
                        c.Invalid, "b2_empty_map_sensitivity_transition"
                    ):
                        b2_read_plan_document(
                            plan,
                            "B2C",
                            "N",
                            "public-server",
                            "public-ca",
                            fixture.channels("B2C"),
                            before,
                            fixture.attributes("B2C", "B"),
                            "127.0.0.1:12345",
                        )

    def test_all_twelve_read_plan_rows_bind_config_state_and_exact_drift(self) -> None:
        # Each N drift binds both null-to-empty values and their public masks.
        import contract as c
        from artifact_scan import b2_read_plan_document

        fixture = B2StateTests()
        count = 0
        for case in c.B2_CASES:
            for stage in c.B2_STAGES[case][1:]:
                plan, before = self.plan(case, stage)
                frozen = c.encode(plan)
                result = b2_read_plan_document(
                    c.strict_json(frozen),
                    case,
                    stage,
                    "public-server",
                    "public-ca",
                    fixture.channels(case),
                    before,
                    fixture.attributes(case, "B"),
                    "127.0.0.1:12345",
                )
                self.assertEqual(result["values"], fixture.attributes(case, stage))
                self.assertEqual(c.encode(plan), frozen)
                count += 1
        self.assertEqual(count, 12)

    def test_read_plan_rejects_unbound_values_actions_masks_and_configuration(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2_read_plan_document

        fixture = B2StateTests()
        for mutation in (
            "variable",
            "extra_variable",
            "provider",
            "configured_signing",
            "extra_module",
            "prior_client",
            "prior_attribute",
            "sensitivity",
            "unknown",
            "action",
            "drift_before",
            "drift_after",
            "missing_drift",
            "extra_resource",
            "omitted_input",
        ):
            plan, before = self.plan("B2S", "N")
            prior = c.mapping(
                c.sequence(
                    c.mapping(
                        c.mapping(c.mapping(plan["prior_state"])["values"])[
                            "root_module"
                        ]
                    )["resources"]
                )[0]
            )
            configuration = c.mapping(plan["configuration"])
            root = c.mapping(configuration["root_module"])
            if mutation == "variable":
                c.mapping(plan["variables"])["b2_encryption_config"] = {
                    "value": {"cert": "public-server"}
                }
            elif mutation == "extra_variable":
                c.mapping(plan["variables"])["provisioning_token"] = {
                    "value": "forbidden"
                }
            elif mutation == "provider":
                c.mapping(c.mapping(configuration["provider_config"])["auth0"])[
                    "full_name"
                ] = "example.invalid/other/other"
            elif mutation == "configured_signing":
                configured = c.mapping(c.sequence(root["resources"])[0])
                c.mapping(configured["expressions"])["signing_keys"] = {
                    "constant_value": []
                }
            elif mutation == "extra_module":
                root["module_calls"] = {"other": {}}
            elif mutation == "prior_client":
                prior["address"] = "auth0_client.other"
            elif mutation == "prior_attribute":
                c.mapping(prior["values"])["unrelated_nested"] = {"inner": [False, {}]}
            elif mutation == "sensitivity":
                c.mapping(prior["sensitive_values"])["unrelated_nested"] = True
            elif mutation in ("unknown", "action"):
                detail = c.mapping(
                    c.mapping(c.sequence(plan["resource_changes"])[0])["change"]
                )
                if mutation == "unknown":
                    detail["after_unknown"] = {"unrelated_nested": True}
                else:
                    detail["actions"] = ["update"]
            elif mutation in ("drift_before", "drift_after"):
                detail = c.mapping(
                    c.mapping(c.sequence(plan["resource_drift"])[0])["change"]
                )
                detail["before" if mutation == "drift_before" else "after"] = {}
            elif mutation == "missing_drift":
                plan["resource_drift"] = []
            elif mutation == "extra_resource":
                c.sequence(plan["resource_changes"]).append({})
            else:
                plan.pop("configuration")
            with self.subTest(mutation=mutation), self.assertRaises(c.Invalid):
                b2_read_plan_document(
                    plan,
                    "B2S",
                    "N",
                    "public-server",
                    "public-ca",
                    fixture.channels("B2S"),
                    before,
                    fixture.attributes("B2S", "B"),
                    "127.0.0.1:12345",
                )
        plan, before = self.plan("B2H", "E")
        plan["resource_changes"] = [{"change": {"actions": ["no-op"]}}]
        with self.assertRaises(c.Invalid):
            b2_read_plan_document(
                plan,
                "B2H",
                "E",
                "public-server",
                "public-ca",
                fixture.channels("B2H"),
                before,
                fixture.attributes("B2H", "B"),
                "127.0.0.1:12345",
            )


class B2BinarySemanticTests(unittest.TestCase):
    @staticmethod
    def packed(value: object) -> bytes:
        """Encode bounded test values; Ellipsis is the explicit cty unknown."""
        import struct

        if value is Ellipsis:
            return bytes.fromhex("d4 00 00")
        if value is None:
            return b"\xc0"
        if type(value) is bool:
            return b"\xc3" if value else b"\xc2"
        if isinstance(value, int):
            return b"\xd3" + struct.pack(">q", value)
        if isinstance(value, str):
            raw = value.encode("utf-8")
            return b"\xdb" + len(raw).to_bytes(4) + raw
        if isinstance(value, bytes):
            return b"\xc6" + len(value).to_bytes(4) + value
        if isinstance(value, list):
            return (
                b"\xdd"
                + len(value).to_bytes(4)
                + b"".join(B2BinarySemanticTests.packed(child) for child in value)
            )
        if isinstance(value, dict):
            return (
                b"\xdf"
                + len(value).to_bytes(4)
                + b"".join(
                    B2BinarySemanticTests.packed(key)
                    + B2BinarySemanticTests.packed(child)
                    for key, child in value.items()
                )
            )
        raise AssertionError("test_value_type")

    def test_typed_projection_retains_all_known_null_and_unknown_positions(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_cty_projection, b2_schema_type

        block: c.Record = {
            "attributes": {
                "name": {"type": "string"},
                "enabled": {"type": "bool"},
                "count": {"type": "number"},
                "empty": {"type": ["map", "string"]},
                "pending": {"type": "string"},
                "nullable": {"type": "string"},
            },
            "block_types": {
                "nested": {
                    "nesting_mode": "list",
                    "block": {"attributes": {"value": {"type": "string"}}},
                },
            },
        }
        raw = self.packed(
            {
                "name": "synthetic",
                "enabled": False,
                "count": 60,
                "empty": {},
                "pending": Ellipsis,
                "nullable": None,
                "nested": [{"value": Ellipsis}, {"value": None}],
            }
        )
        scanner = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
        scanner.msgpack(raw)
        self.assertEqual(
            b2_cty_projection(scanner, "/MessagePack", b2_schema_type(block)),
            (
                {
                    "name": "synthetic",
                    "enabled": False,
                    "count": 60,
                    "empty": {},
                    "nullable": None,
                    "nested": [{}, {"value": None}],
                },
                {"empty": {}, "pending": True, "nested": [{"value": True}, {}]},
            ),
        )
        self.assertEqual(scanner.parsed_buffers[(None, "/MessagePack")], raw)
        invalid_types: tuple[c.JSON, ...] = (
            "string",
            ["object", {}],
            ["list", "string"],
            ["map", "bool"],
        )
        for bad_type in invalid_types:
            with self.assertRaises(c.Invalid):
                b2_cty_projection(scanner, "/MessagePack", bad_type)
        for kind, value in (
            ("string", True),
            ("bool", 1),
            ("number", "1e99999"),
            (["tuple", ["string"]], []),
        ):
            broken = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
            broken.msgpack(self.packed(value))
            with self.assertRaises(c.Invalid):
                b2_cty_projection(broken, "/MessagePack", cast(c.JSON, kind))

    def test_dynamic_type_and_refinements_are_checked_on_the_same_parse(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_cty_projection

        for value in (None, {"cert": "public"}, {"cert": Ellipsis}):
            scanner = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
            scanner.msgpack(self.packed([b'["object",{"cert":"string"}]', value]))
            projected, mask = b2_cty_projection(scanner, "/MessagePack", "dynamic")
            self.assertEqual(
                projected,
                None if value is None else {} if value["cert"] is Ellipsis else value,
            )
            self.assertEqual(
                mask, {"cert": True} if value and value["cert"] is Ellipsis else {}
            )
        scanner = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
        scanner.msgpack(bytes.fromhex("c7 04 0c 81 02 a1 78"))
        self.assertEqual(
            b2_cty_projection(scanner, "/MessagePack", "string"), (None, True)
        )
        with self.assertRaisesRegex(c.Invalid, "b2_cty_refinement_type"):
            b2_cty_projection(scanner, "/MessagePack", "number")
        invalid = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
        invalid.msgpack(self.packed([b'"string"', True]))
        with self.assertRaisesRegex(c.Invalid, "b2_cty_string"):
            b2_cty_projection(invalid, "/MessagePack", "dynamic")

    @staticmethod
    def protobuf_field(number: int, value: int | bytes) -> bytes:
        def varint(number_value: int) -> bytes:
            encoded = bytearray()
            while number_value >= 128:
                encoded.append((number_value & 127) | 128)
                number_value >>= 7
            return bytes(encoded) + bytes([number_value])

        key = varint(number * 8 + (2 if isinstance(value, bytes) else 0))
        return key + (
            varint(len(value)) + value if isinstance(value, bytes) else varint(value)
        )

    def binary_model(
        self,
        case: str,
        stage: str,
    ) -> tuple[dict[str, bytes], contract.Record, contract.Record, bytes | None]:
        import contract as c

        field = self.protobuf_field
        schema: c.Record = {
            "version": 0,
            "block": {
                "attributes": {
                    "id": {"type": "string", "computed": True},
                    "client_id": {"type": "string", "computed": True},
                    "name": {"type": "string"},
                    "signing_keys": {
                        "type": ["list", ["map", "string"]],
                        "computed": True,
                        "sensitive": True,
                    },
                    "encryption_key": {"type": ["map", "string"], "optional": True},
                }
            },
        }
        source = Path(__file__).resolve().parents[1] / "cases/client_key_material"
        main = (source / "main.tf").read_bytes()
        lock = (source / ".terraform.lock.hcl").read_bytes()
        variable_config: c.JSON = (
            {"cert": "configured-public"} if case in ("B2C", "B2H") else None
        )
        old_values: c.Record = {
            "id": "gmi-synthetic-client",
            "client_id": "gmi-synthetic-client",
            "name": "gmi-synthetic-client",
            "signing_keys": [],
            "encryption_key": variable_config,
        }
        current_values = dict(old_values)
        if stage == "N":
            current_values["signing_keys"] = [{"cert": "public-server"}]
        if stage == "R":
            old_values["signing_keys"] = [{"cert": "public-server"}]
        if stage == "E" and case == "B2H":
            current_values["encryption_key"] = None
        elif stage == "E" and case == "B2P":
            current_values["encryption_key"] = {}
        before_sensitive: c.Record = {"signing_keys": True, "encryption_key": True}
        after_sensitive = dict(before_sensitive)
        identity: c.Record = {
            "address": "auth0_client.synthetic",
            "mode": "managed",
            "type": "auth0_client",
            "name": "synthetic",
            "provider_name": c.PROVIDER,
        }
        after_unknown: c.Record = {}
        after_values: c.Record = current_values
        packed_after: object = current_values
        if stage == "B":
            after_values = {
                "name": "gmi-synthetic-client",
                "encryption_key": variable_config,
            }
            packed_after = {
                **after_values,
                "id": Ellipsis,
                "client_id": Ellipsis,
                "signing_keys": Ellipsis,
            }
            after_unknown = {"id": True, "client_id": True, "signing_keys": True}
            if variable_config is not None:
                after_unknown["encryption_key"] = {}

        def mark() -> bytes:
            return field(1, field(1, b"encryption_key"))

        def resource(action: int, old: object, new: object, *, drift: bool) -> bytes:
            content = field(1, action) if action else b""
            values = [old, new] if action == 3 else [new]
            content += b"".join(
                field(2, field(1, self.packed(value))) for value in values
            )
            if action != 1:
                content += field(3, mark())
            content += field(4, mark())
            result = (
                field(8, b'provider["registry.terraform.io/auth0/auth0"]')
                + field(9, content)
                + field(13, b"auth0_client.synthetic")
            )
            return result if drift else result + field(10, b'{"_new_extra_shim":{}}')

        show: c.Record = {
            "format_version": "1.2",
            "terraform_version": c.TF_VERSION,
            "applyable": stage == "B" or stage in ("R", "E"),
            "complete": True,
            "errored": False,
            "timestamp": "2026-09-08T00:00:00Z",
            "variables": {
                "domain": {"value": "127.0.0.1:12345"},
                "b2_encryption_config": {"value": variable_config},
            },
        }
        binary = field(1, 3) + field(14, c.TF_VERSION.encode()) + field(26, 1)
        binary += field(21, b"2026-09-08T00:00:00Z") + field(28, b"provisioning_token")
        if show["applyable"]:
            binary += field(25, 1)
        if stage in ("R", "E"):
            binary += field(17, 2)
        for name, value, kind in (
            ("domain", "127.0.0.1:12345", b'"string"'),
            ("b2_encryption_config", variable_config, b'["object",{"cert":"string"}]'),
        ):
            binary += field(
                2,
                field(1, name.encode())
                + field(2, field(1, self.packed([kind, value]))),
            )
        binary += field(
            13,
            field(1, b"local")
            + field(3, b"default")
            + field(2, field(1, self.packed({"path": None, "workspace_dir": None}))),
        )
        if stage in ("B", "N"):
            action = 1 if stage == "B" else 0
            binary += field(3, resource(action, old_values, packed_after, drift=False))
            show["resource_changes"] = [
                {
                    **identity,
                    "change": {
                        "actions": ["create" if stage == "B" else "no-op"],
                        "before": None if stage == "B" else current_values,
                        "after": after_values,
                        "after_unknown": after_unknown,
                        "before_sensitive": False if stage == "B" else before_sensitive,
                        "after_sensitive": after_sensitive,
                    },
                }
            ]
        if stage != "B" and old_values != current_values:
            binary += field(18, resource(3, old_values, current_values, drift=True))
            show["resource_drift"] = [
                {
                    **identity,
                    "change": {
                        "actions": ["update"],
                        "before": old_values,
                        "after": current_values,
                        "after_unknown": {},
                        "before_sensitive": before_sensitive,
                        "after_sensitive": after_sensitive,
                    },
                }
            ]
        empty: c.Record = {
            "version": 4,
            "terraform_version": c.TF_VERSION,
            "lineage": "",
            "serial": 0,
            "outputs": {},
            "resources": [],
            "check_results": None,
        }
        old_state: c.Record = {
            **empty,
            "serial": 41,
            "lineage": "actual-test-lineage",
            "resources": [
                {
                    "mode": "managed",
                    "type": "auth0_client",
                    "name": "synthetic",
                    "provider": 'provider["registry.terraform.io/auth0/auth0"]',
                    "instances": [
                        {
                            "schema_version": 0,
                            "identity_schema_version": 0,
                            "attributes": old_values,
                            "sensitive_attributes": [],
                            "private": base64.b64encode(
                                b'{"_new_extra_shim":{}}'
                            ).decode(),
                        }
                    ],
                }
            ],
        }
        current_state = c.mapping(c.strict_json(c.encode(old_state)))
        c.mapping(
            c.sequence(
                c.mapping(c.sequence(current_state["resources"])[0])["instances"]
            )[0]
        )["attributes"] = current_values
        if stage != "B":
            show["prior_state"] = {
                "values": {
                    "root_module": {
                        "resources": [
                            {
                                **identity,
                                "schema_version": 0,
                                "values": current_values,
                                "sensitive_values": after_sensitive,
                            }
                        ]
                    }
                },
            }
        return (
            {
                "tfplan": binary,
                "tfstate": c.encode(empty if stage == "B" else current_state),
                "tfstate-prev": c.encode(
                    empty if stage == "B" else {**old_state, "serial": 0, "lineage": ""}
                ),
                "tfconfig/modules.json": c.encode([{"Key": "", "Dir": "."}]),
                "tfconfig/m-/main.tf": main,
                ".terraform.lock.hcl": (
                    b'# This file is maintained automatically by "terraform init".\n'
                    b"# Manual edits may be lost in future updates.\n\n"
                    + lock.split(b"\n", 1)[1]
                ),
            },
            show,
            schema,
            None if stage == "B" else c.encode(old_state),
        )

    def test_complete_binary_models_bind_every_original_member_and_stage(self) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_binary_plan_document
        from isolation import write_private

        source = Path(__file__).resolve().parents[1] / "cases/client_key_material"
        for case in c.B2_CASES:
            for stage in c.B2_STAGES[case]:
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    members, show, schema, previous = self.binary_model(case, stage)
                    archive = io.BytesIO()
                    with zipfile.ZipFile(
                        archive, "w", compression=zipfile.ZIP_DEFLATED
                    ) as stream:
                        for name, raw in members.items():
                            stream.writestr(name, raw)
                    path = Path(folder) / "original.tfplan"
                    write_private(path, archive.getvalue())
                    scanner = Scanner(
                        {"T": "gmi_T_" + "a" * 48}, collect_locations=True
                    )
                    self.assertEqual(scanner.artifact(path)["check"], "clear")
                    b2_binary_plan_document(
                        scanner,
                        case,
                        stage,
                        show,
                        schema,
                        (source / "main.tf").read_bytes(),
                        (source / ".terraform.lock.hcl").read_bytes(),
                        previous,
                    )

    def test_binary_semantics_reject_tampered_originals_and_projection_substitution(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner, b2_binary_plan_document
        from isolation import write_private

        source = Path(__file__).resolve().parents[1] / "cases/client_key_material"
        mutations = (
            "extra_member",
            "changed_fixture",
            "changed_lock",
            "module_source",
            "duplicate_version",
            "target",
            "extra_apply_input",
            "duplicate_variable",
            "backend",
            "private",
            "unknown_to_null",
            "show_value",
            "show_mask",
            "previous_header",
            "current_header",
            "state_attribute",
            "state_private",
        )
        for mutation in mutations:
            stage = (
                "N"
                if mutation
                in (
                    "previous_header",
                    "current_header",
                    "state_attribute",
                    "state_private",
                )
                else "B"
            )
            members, show, schema, previous = self.binary_model("B2S", stage)
            if mutation == "extra_member":
                members["tfconfig/m-/extra.tf"] = b"# unexpected source\n"
            elif mutation == "changed_fixture":
                members["tfconfig/m-/main.tf"] += b"# unexpected suffix\n"
            elif mutation == "changed_lock":
                members[".terraform.lock.hcl"] = members[".terraform.lock.hcl"].replace(
                    b"1.56.0", b"1.55.0"
                )
            elif mutation == "module_source":
                members["tfconfig/modules.json"] = c.encode(
                    [{"Key": "", "Dir": ".", "Source": "unexpected"}]
                )
            elif mutation in ("duplicate_version", "target", "extra_apply_input"):
                extra_fields: dict[str, tuple[int, int | bytes]] = {
                    "duplicate_version": (1, 3),
                    "target": (5, b"auth0_client.synthetic"),
                    "extra_apply_input": (28, b"domain"),
                }
                number, value = extra_fields[mutation]
                members["tfplan"] += self.protobuf_field(number, value)
            elif mutation == "duplicate_variable":
                value = self.protobuf_field(1, b"domain") + self.protobuf_field(
                    2,
                    self.protobuf_field(
                        1, self.packed([b'"string"', "127.0.0.1:12345"])
                    ),
                )
                members["tfplan"] += self.protobuf_field(2, value)
            elif mutation == "backend":
                members["tfplan"] = members["tfplan"].replace(b"local", b"wrong")
            elif mutation == "private":
                members["tfplan"] = members["tfplan"].replace(
                    b"_new_extra_shim", b"_bad_extra_shim"
                )
            elif mutation == "unknown_to_null":
                members["tfplan"] = members["tfplan"].replace(
                    bytes.fromhex("d4 00 00"),
                    bytes.fromhex("c0 c0 c0"),
                    1,
                )
            elif mutation in ("show_value", "show_mask"):
                change = c.mapping(
                    c.mapping(c.sequence(show["resource_changes"])[0])["change"]
                )
                if mutation == "show_value":
                    c.mapping(change["after"])["name"] = "substituted"
                else:
                    change["after_sensitive"] = True
            else:
                member = "tfstate-prev" if mutation == "previous_header" else "tfstate"
                state = c.mapping(c.strict_json(members[member]))
                if mutation in ("previous_header", "current_header"):
                    state["serial"] = 99
                else:
                    instance = c.mapping(
                        c.sequence(
                            c.mapping(c.sequence(state["resources"])[0])["instances"]
                        )[0]
                    )
                    if mutation == "state_attribute":
                        c.mapping(instance["attributes"])["name"] = "substituted"
                    else:
                        instance["private"] = "bnVsbA=="
                members[member] = c.encode(state)
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as folder,
            ):
                archive = io.BytesIO()
                with zipfile.ZipFile(
                    archive, "w", compression=zipfile.ZIP_DEFLATED
                ) as stream:
                    for name, raw in members.items():
                        stream.writestr(name, raw)
                path = Path(folder) / "tampered.tfplan"
                write_private(path, archive.getvalue())
                scanner = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
                with self.assertRaises(c.Invalid):
                    scanner.artifact(path)
                    b2_binary_plan_document(
                        scanner,
                        "B2S",
                        stage,
                        show,
                        schema,
                        (source / "main.tf").read_bytes(),
                        (source / ".terraform.lock.hcl").read_bytes(),
                        previous,
                    )

    def test_protobuf_repeated_fields_remain_available_for_scope_validation(
        self,
    ) -> None:
        # The semantic owner receives every repetition with its original ordinal.
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        raw = b"\x08\x03\x08\x03\x2a\x01a\x2a\x01b\x72"
        raw += bytes([len(c.TF_VERSION)]) + c.TF_VERSION.encode("ascii")
        scanner = Scanner({"T": "gmi_T_" + "a" * 48}, collect_locations=True)
        scanner.protobuf(raw)
        self.assertEqual(scanner.protobuf_values["/Plan"][1], [3, 3])
        self.assertEqual(scanner.protobuf_values["/Plan"][5], [b"a", b"b"])
        self.assertEqual(scanner.protobuf_fields["/Plan"][5], b"b")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "next.json"
            write_private(path, b"null")
            scanner.artifact(path)
            self.assertEqual(scanner.protobuf_values, {})


class B2ConfiguredRemovalFindingTests(unittest.TestCase):
    def test_invalid_effect_origin_retains_every_observed_hazard_and_foreign_match(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2u_scan_input_originals
        from isolation import input_role, write_private
        from synthetic_api import b2_pem

        channels = B2ConfiguredRemovalStateTests().channels("B2UH")
        foreign = "gmi_T_" + "f" * 48
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "B2UH/inputs/effect-1.json"
            path.parent.mkdir(parents=True, mode=0o700)
            raw = c.encode(
                {
                    "after": {"encryption_key": {"cert": b2_pem(channels["HE"])}},
                    "unbound": foreign,
                }
            )
            write_private(path, raw)
            producer, role = input_role(path.name, "B2UH")
            registry: c.Record = {
                "schema": "b2u_input_registry_v1",
                "entries": [
                    {
                        "path": path.name,
                        "sha256": c.sha256(raw),
                        "type": "file",
                        "bytes": len(raw),
                        "producer": producer,
                        "class": role,
                        "checkpoint_id": "B2UH_B_08",
                    }
                ],
            }
            findings: list[c.JSON] = []
            failures: list[str] = []
            available = b2u_scan_input_originals(
                root,
                "B2UH_B_08",
                registry,
                {**channels, "B2UP_T": foreign},
                "public-server",
                findings,
                failures,
            )
            self.assertFalse(available)
            self.assertTrue(failures)
            self.assertEqual(
                {c.mapping(item)["channel"] for item in findings}, {"HE", "B2UP_T"}
            )
            self.assertEqual(len(findings), 4)
            self.assertTrue(
                all(c.mapping(item)["expected"] is False for item in findings)
            )
            self.assertTrue(
                all(
                    c.mapping(item)["artifact_sha256"] == c.sha256(raw)
                    for item in findings
                )
            )
            self.assertEqual(path.read_bytes(), raw)

    def findings(
        self,
        root: Path,
        ref: str,
        checkpoint: str,
        raw: bytes,
        channels: dict[str, str],
        *,
        wire: bool = False,
    ) -> list[contract.Record]:
        import contract as c
        from artifact_scan import Scanner, b2u_artifact_findings
        from isolation import write_private

        path = root / ref
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        write_private(path, raw)
        scanner = Scanner(channels, collect_locations=True, collect_spans=True)
        metadata = scanner.artifact(
            path, json_output=ref.endswith("/show_plan.stdout"), wire_json=wire
        )
        result = [
            c.mapping(item)
            for item in b2u_artifact_findings(
                root,
                scanner,
                checkpoint,
                ref,
                metadata,
                "public-server",
            )
        ]
        self.assertEqual(len(result), len(scanner.occurrences))
        self.assertEqual(len({c.encode(item) for item in result}), len(result))
        for finding in result:
            self.assertEqual(len(finding), 15)
            self.assertGreater(
                c.integer(finding["occurrence_end"]),
                c.integer(finding["occurrence_start"]),
            )
            self.assertEqual(finding["artifact_sha256"], c.sha256(raw))
        return result

    def test_state_backup_and_update_plan_origins_follow_new_chronology(self) -> None:
        import contract as c

        fixture = B2ConfiguredRemovalStateTests()
        for case in c.B2U_CASES:
            for stage in c.B2U_STAGES:
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    checkpoint = case + "_" + stage + ("_08" if stage == "B" else "_03")
                    findings = self.findings(
                        Path(folder),
                        case + "/outputs/work/terraform.tfstate",
                        checkpoint,
                        c.encode(fixture.state(case, stage, 41)),
                        fixture.channels(case),
                    )
                    self.assertEqual(
                        bool(findings), case == "B2UH" and stage in ("B", "N")
                    )
                    self.assertTrue(
                        all(
                            item["expected"] is True and item["origin"] == "state"
                            for item in findings
                        )
                    )
            for stage in ("N", "U", "V"):
                with (
                    self.subTest(plan_case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    plan, _ = B2ConfiguredRemovalPlanTests().plan(case, stage)
                    findings = self.findings(
                        Path(folder),
                        case + "/outputs/capture/" + stage + "/show_plan.stdout",
                        case + "_" + stage + "_02",
                        c.encode(plan),
                        fixture.channels(case),
                    )
                    self.assertEqual(bool(findings), case == "B2UH" and stage != "V")
                    self.assertTrue(all(item["expected"] for item in findings))
                    if case == "B2UH" and stage == "U":
                        self.assertEqual(
                            {item["origin"] for item in findings}, {"plan_previous"}
                        )
            with (
                self.subTest(backup_case=case),
                tempfile.TemporaryDirectory() as folder,
            ):
                findings = self.findings(
                    Path(folder),
                    case + "/outputs/work/terraform.tfstate.backup",
                    case + "_V_05",
                    c.encode(fixture.state(case, "N", 42)),
                    fixture.channels(case),
                )
                self.assertEqual(bool(findings), case == "B2UH")
                self.assertTrue(
                    all(
                        item["expected"] and item["origin"] == "backup"
                        for item in findings
                    )
                )

    def test_expected_duplicate_foreign_and_removed_value_hits_are_all_retained(
        self,
    ) -> None:
        import contract as c
        from synthetic_api import b2_pem

        fixture = B2ConfiguredRemovalStateTests()
        own = fixture.channels("B2UH")
        channels = {"B2UH_" + key: value for key, value in own.items()}
        channels["B2UP_T"] = "gmi_T_" + "e" * 48
        document = fixture.state("B2UH", "N", 42)
        fixture.attributes(document)["unrelated"] = {
            "duplicates": [b2_pem(own["HE"]), b2_pem(own["HE"])],
            "foreign": channels["B2UP_T"],
            "token": own["T"],
        }
        with tempfile.TemporaryDirectory() as folder:
            findings = self.findings(
                Path(folder),
                "B2UH/outputs/work/terraform.tfstate",
                "B2UH_N_03",
                c.encode(document),
                channels,
            )
            expected = [item for item in findings if item["expected"]]
            unexpected = [item for item in findings if not item["expected"]]
            self.assertTrue(expected)
            self.assertTrue(all(item["channel"] == "HE" for item in expected))
            self.assertEqual(
                {item["channel"] for item in unexpected}, {"HE", "T", "B2UP_T"}
            )
            for index in (0, 1):
                self.assertTrue(
                    any(
                        "/unrelated/duplicates/" + str(index)
                        in c.string(item["location"])
                        for item in unexpected
                    )
                )
        for stage in ("U", "V"):
            with (
                self.subTest(removed_stage=stage),
                tempfile.TemporaryDirectory() as folder,
            ):
                document = fixture.state("B2UH", stage, 43)
                fixture.attributes(document)["encryption_key"] = {
                    "cert": b2_pem(own["HE"])
                }
                findings = self.findings(
                    Path(folder),
                    "B2UH/outputs/work/terraform.tfstate",
                    "B2UH_" + stage + "_03",
                    c.encode(document),
                    own,
                )
                self.assertTrue(findings)
                self.assertTrue(
                    all(
                        not item["expected"]
                        and item["disposition"] == "unexpected_hazard"
                        for item in findings
                    )
                )
        with tempfile.TemporaryDirectory() as folder:
            document = fixture.state("B2UP", "N", 42)
            fixture.attributes(document)["encryption_key"] = {"cert": b2_pem(own["HE"])}
            findings = self.findings(
                Path(folder),
                "B2UP/outputs/work/terraform.tfstate",
                "B2UP_N_03",
                c.encode(document),
                {"B2UH_HE": own["HE"]},
            )
            self.assertTrue(findings)
            self.assertTrue(
                all(item["disposition"] == "unexpected_hazard" for item in findings)
            )

    def test_raw_configuration_create_effect_and_wire_body_use_same_parser_spans(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2u_require_hazard_evidence
        from synthetic_api import b2_create_request, b2_pem

        channels = B2ConfiguredRemovalStateTests().channels("B2UH")
        configuration: c.Record = {"cert": b2_pem(channels["HE"])}
        create = b2_create_request(configuration)
        after = {
            **create,
            "client_id": "gmi-synthetic-client",
            "client_secret": channels["G"],
        }
        effect: c.Record = {
            "schema": "b2u_effect_v1",
            "case_id": "B2UH",
            "stage_id": "B",
            "command_id": "B2UH_B_08",
            "request_index": 1,
            "request_ordinal": 1,
            "revision": 1,
            "operation": "create",
            "before_sha256": None,
            "after_sha256": c.sha256(c.encode(after)),
            "after": after,
            "previous_effect_sha256": None,
            "semantic_change": True,
        }
        c.validate_b2u_effect(effect)
        body = c.encode(create)
        wire = (
            b"POST /api/v2/clients HTTP/1.1\r\nAuthorization: Bearer "
            + channels["T"].encode()
            + b"\r\nContent-Type: application/json\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\n\r\n"
            + body
        )
        for name, raw, origin in (
            ("b2u-configuration-0.json", c.encode(configuration), "configuration"),
            ("request-1.http", wire, "wire_request"),
            ("effect-1.json", c.encode(effect), "service_effect"),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                # Raw T/G custody is validated by the closed wire/effect contracts.
                # This independent HE scan cannot be mistaken for an output exclusion.
                findings = self.findings(
                    Path(folder),
                    "B2UH/inputs/" + name,
                    "B2UH_B_08",
                    raw,
                    {"HE": channels["HE"]},
                    wire=name.endswith(".http"),
                )
                self.assertTrue(findings)
                self.assertTrue(
                    all(
                        item["expected"] and item["origin"] == origin
                        for item in findings
                    )
                )
                if origin == "configuration":
                    for item in findings:
                        item["command_id"] = "B2UH_B_01"
                    b2u_require_hazard_evidence(
                        "B2UH_B_01",
                        [item for item in findings],
                        {"B2UH/inputs/" + name},
                    )
                    with self.assertRaises(c.Failure):
                        b2u_require_hazard_evidence(
                            "B2UH_B_01", [], {"B2UH/inputs/" + name}
                        )
                    with self.assertRaises(c.Invalid):
                        b2u_require_hazard_evidence(
                            "B2UH_B_01", [item for item in findings], set()
                        )
        for name, checkpoint, raw in (
            ("b2u-configuration-1.json", "B2UH_U_01", c.encode(configuration)),
            ("request-6.http", "B2UH_U_03", wire),
            (
                "response-1.http",
                "B2UH_B_08",
                b"HTTP/1.1 201 OK\r\n\r\n" + c.encode(configuration),
            ),
        ):
            with (
                self.subTest(forbidden_input=name),
                tempfile.TemporaryDirectory() as folder,
            ):
                findings = self.findings(
                    Path(folder),
                    "B2UH/inputs/" + name,
                    checkpoint,
                    raw,
                    {"HE": channels["HE"]},
                    wire=name.endswith(".http"),
                )
                self.assertTrue(findings)
                self.assertTrue(all(not item["expected"] for item in findings))

    def test_sealed_copy_reconstructs_original_occurrences_without_current_state(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import (
            Scanner,
            b2u_artifact_findings,
            b2u_original_findings_from_copy,
        )
        from isolation import write_private

        fixture = B2ConfiguredRemovalStateTests()
        channels = fixture.channels("B2UH")
        checkpoint = "B2UH_N_03"
        original = "B2UH/outputs/work/terraform.tfstate"
        copied = "checkpoints/" + checkpoint + "/outputs/work/terraform.tfstate"
        value = fixture.state("B2UH", "N", 42)
        fixture.attributes(value)["unrelated"] = channels["T"]
        raw = c.encode(value)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (original, copied):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                write_private(path, raw)
            scanner = Scanner(channels, collect_locations=True, collect_spans=True)
            metadata = scanner.artifact(root / original)
            first = b2u_artifact_findings(
                root, scanner, checkpoint, original, metadata, "public-server"
            )
            snapshot: c.Record = {
                **metadata,
                "original_path": original,
                "copy_path": copied,
                "copy_sha256": c.sha256(raw),
                "mirror_target": None,
                "mirror_target_sha256": None,
            }
            copied_metadata = scanner.artifact(root / copied)
            copied_findings = b2u_artifact_findings(
                root,
                scanner,
                checkpoint,
                copied,
                copied_metadata,
                "public-server",
                snapshot=snapshot,
            )
            # The current state has advanced; the sealed predecessor remains authority.
            (root / original).write_bytes(c.encode(fixture.state("B2UH", "U", 43)))
            reconstructed = b2u_original_findings_from_copy(
                scanner,
                checkpoint,
                snapshot,
                copied_findings,
                "public-server",
            )
            self.assertEqual(c.encode(reconstructed), c.encode(first))
            self.assertTrue(
                any(c.mapping(item)["expected"] is False for item in reconstructed)
            )
            for change in (
                {"copy_sha256": "f" * 64},
                {"original_path": "B2UH/outputs/capture/N/output.stdout"},
                {"copy_path": "checkpoints/B2UH_U_03/outputs/work/terraform.tfstate"},
            ):
                with self.subTest(change=change), self.assertRaises(c.Invalid):
                    b2u_original_findings_from_copy(
                        scanner,
                        checkpoint,
                        {**snapshot, **change},
                        copied_findings,
                        "public-server",
                    )
            with self.assertRaises(c.Invalid):
                b2u_original_findings_from_copy(
                    scanner,
                    checkpoint,
                    snapshot,
                    copied_findings[:-1],
                    "public-server",
                )

    def test_registered_input_scan_preserves_hazard_and_foreign_occurrences(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2u_require_hazard_evidence, b2u_scan_input_originals
        from isolation import input_role, write_private
        from synthetic_api import b2u_configuration

        channels = B2ConfiguredRemovalStateTests().channels("B2UH")
        foreign = "gmi_T_" + "9" * 48
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inputs = root / "B2UH/inputs"
            inputs.mkdir(parents=True, mode=0o700)
            path = inputs / "b2u-configuration-0.json"
            content = c.encode(b2u_configuration("B2UH", "public-ca", channels))
            write_private(path, content)
            producer, role = input_role(path.name, "B2UH")

            def registry(raw: bytes) -> c.Record:
                return {
                    "schema": "b2u_input_registry_v1",
                    "entries": [
                        {
                            "path": path.name,
                            "sha256": c.sha256(raw),
                            "type": "file",
                            "bytes": len(raw),
                            "producer": producer,
                            "class": role,
                            "checkpoint_id": None,
                        }
                    ],
                }

            findings: list[c.JSON] = []
            failures: list[str] = []
            available = b2u_scan_input_originals(
                root,
                "B2UH_B_01",
                registry(content),
                {**channels, "B2UP_T": foreign},
                "public-server",
                findings,
                failures,
            )
            self.assertFalse(failures)
            self.assertTrue(findings)
            self.assertTrue(all(c.mapping(item)["expected"] for item in findings))
            self.assertEqual(available, {"B2UH/inputs/" + path.name})
            b2u_require_hazard_evidence("B2UH_B_01", findings, available)
            changed = c.encode({**c.mapping(c.strict_json(content)), "other": foreign})
            path.write_bytes(changed)
            findings.clear()
            available = b2u_scan_input_originals(
                root,
                "B2UH_B_01",
                registry(changed),
                {**channels, "B2UP_T": foreign},
                "public-server",
                findings,
                failures,
            )
            self.assertFalse(failures)
            self.assertTrue(
                any(c.mapping(item)["channel"] == "B2UP_T" for item in findings)
            )
            self.assertTrue(all(not c.mapping(item)["expected"] for item in findings))
            with self.assertRaises(c.Failure):
                b2u_require_hazard_evidence("B2UH_B_01", findings, available)
            findings.clear()
            available = b2u_scan_input_originals(
                root,
                "B2UH_B_01",
                registry(content),
                channels,
                "public-server",
                findings,
                failures,
            )
            self.assertFalse(available)
            self.assertTrue(failures)
            with self.assertRaises(c.Invalid):
                b2u_require_hazard_evidence("B2UH_B_01", findings, available)


class B2ConfiguredRemovalScannerTests(unittest.TestCase):
    """The same scanner owns every repeated new-family span."""

    def test_malformed_escaped_json_retains_matches_without_field_ownership(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner
        from isolation import write_private

        marker = "gmi_G_" + "a" * 48
        escaped = "".join(chr(92) + f"u{ord(char):04x}" for char in marker)
        for suffix in (b"", b"} null", b","):
            with self.subTest(suffix=suffix), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "broken.json"
                raw = b'{"value":"' + escaped.encode() + b'"' + suffix
                write_private(path, raw)
                retained: dict[str, c.Record] = {}
                occurrences: dict[str, list[c.Record]] = {}
                scanner = Scanner(
                    {"G": marker},
                    collect_locations=True,
                    collect_spans=True,
                    retained_artifacts=retained,
                    retained_failed_occurrences=occurrences,
                )
                with self.assertRaisesRegex(c.Invalid, "^malformed_json$"):
                    scanner.artifact(path)
                self.assertEqual(scanner.matches, {"G"})
                self.assertFalse(scanner.json_documents)
                self.assertFalse(scanner.byte_owners)
                record = retained[path.absolute().as_posix()]
                self.assertEqual(record["sha256"], c.sha256(raw))
                self.assertEqual(
                    (record["check"], record["completeness"]), ("match", "incomplete")
                )
                findings = occurrences[path.absolute().as_posix()]
                self.assertTrue(findings)
                self.assertTrue(
                    all(
                        item["channel"] == "G"
                        and item["location_kind"] == "decoded_value"
                        for item in findings
                    )
                )
                self.assertTrue(
                    all(
                        c.integer(item["occurrence_end"])
                        - c.integer(item["occurrence_start"])
                        == len(marker)
                        for item in findings
                    )
                )
                old = Scanner({"G": marker}, collect_locations=True)
                with self.assertRaisesRegex(c.Invalid, "^malformed_json$"):
                    old.artifact(path)
                self.assertFalse(old.matches)

    def test_repeated_spans_are_replayed_at_each_owner_without_new_inspection(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import Scanner

        marker = "gmi_HE_" + "a" * 48
        raw = (marker + "!" + marker).encode()
        scanner = Scanner({"HE": marker}, collect_locations=True, collect_spans=True)
        scanner.location_kind = "json_pointer"
        scanner.location_path = "/expected/cert"
        scanner.inspect(raw)
        direct = [
            item
            for item in scanner.occurrences
            if c.string(item["position"]).startswith("ascii:")
        ]
        spans = [(item["occurrence_start"], item["occurrence_end"]) for item in direct]
        self.assertEqual(
            spans, [(0, len(marker)), (len(marker) + 1, 2 * len(marker) + 1)]
        )
        nodes, charged, count = (
            scanner.nodes,
            scanner.inspected_bytes,
            len(scanner.occurrences),
        )
        scanner.location_path = "/unexpected/cert"
        scanner.inspect(raw)
        self.assertEqual((scanner.nodes, scanner.inspected_bytes), (nodes, charged))
        self.assertEqual(len(scanner.occurrences), 2 * count)
        self.assertTrue(
            all(
                item["location"] == "/unexpected/cert"
                for item in scanner.occurrences[count:]
            )
        )
        self.assertEqual(
            [
                (item["occurrence_start"], item["occurrence_end"])
                for item in scanner.occurrences[count:]
            ],
            [
                (item["occurrence_start"], item["occurrence_end"])
                for item in scanner.occurrences[:count]
            ],
        )
        self.assertLessEqual(scanner.inspected_bytes, 4194304)
        old = Scanner({"HE": marker}, collect_locations=True)
        old.inspect(raw)
        self.assertTrue(all(len(item) == 5 for item in old.occurrences))
        with self.assertRaises(c.Invalid):
            Scanner({"HE": marker}, collect_spans=True)

    def test_encoded_member_offsets_and_complete_cache_charge(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        marker = "gmi_HE_" + "b" * 48
        raw = (marker + "!" + marker).encode()
        encoded = base64.b64encode(raw)
        scanner = Scanner({"HE": marker}, collect_locations=True, collect_spans=True)
        scanner.inspect(encoded)
        matches = [
            item
            for item in scanner.occurrences
            if "candidate:" in c.string(item["position"])
            and "/ascii:" in c.string(item["position"])
        ]
        self.assertEqual(
            [(item["occurrence_start"], item["occurrence_end"]) for item in matches],
            [(0, len(marker)), (len(marker) + 1, 2 * len(marker) + 1)],
        )
        old = Scanner({"HE": marker}, collect_locations=True)
        old.inspect(encoded)
        retained_hits = sum(len(hits) for hits in scanner.inspection_locations.values())
        self.assertEqual(
            scanner.inspected_bytes - old.inspected_bytes, 16 * retained_hits
        )
        uncached = Scanner({"HE": marker}, collect_locations=True, collect_spans=True)
        uncached.inspected_bytes = 4194304
        uncached.inspect(raw)
        self.assertFalse(uncached.inspected)
        self.assertFalse(uncached.inspection_locations)
        count = len(uncached.occurrences)
        uncached.location_path = "/second"
        uncached.inspect(raw)
        self.assertEqual(len(uncached.occurrences), count * 2)
        self.assertEqual(uncached.inspected_bytes, 4194304)

    def test_new_capture_stages_use_the_same_parser_with_closed_selection(self) -> None:
        import contract as c
        from artifact_scan import Scanner

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for stage in ("B", "N", "U", "V", "R", "E"):
                parent = root / "capture" / stage
                parent.mkdir(parents=True, mode=0o700)
                path = parent / "show_plan.stdout"
                path.write_bytes(b"{}\n")
                os.chmod(path, 0o600)
                scanner = Scanner({}, collect_locations=True, collect_spans=True)
                if stage in ("B", "N", "U", "V"):
                    self.assertEqual(
                        scanner.artifact(path, json_output=True)["format"], "JSON"
                    )
                else:
                    with self.assertRaises(c.Invalid):
                        scanner.artifact(path, json_output=True)
                old = Scanner({}, collect_locations=True)
                if stage in ("B", "N", "R", "E"):
                    self.assertEqual(
                        old.artifact(path, json_output=True)["format"], "JSON"
                    )
                else:
                    with self.assertRaises(c.Invalid):
                        old.artifact(path, json_output=True)


class B2ConfiguredRemovalBinaryTests(unittest.TestCase):
    def model(
        self, stage: str, mutation: str = "none"
    ) -> tuple[dict[str, bytes], contract.Record, contract.Record, bytes]:
        import copy

        import contract as c

        fixture = B2BinarySemanticTests()
        field, packed = fixture.protobuf_field, fixture.packed
        members, show, schema, original = fixture.binary_model("B2C", "R")
        assert original is not None
        previous = c.mapping(c.strict_json(original))
        instance = c.mapping(
            c.sequence(c.mapping(c.sequence(previous["resources"])[0])["instances"])[0]
        )
        before: c.Record = {
            "id": "gmi-synthetic-client",
            "client_id": "gmi-synthetic-client",
            "name": "gmi-synthetic-client",
            "signing_keys": [{"cert": "public-server"}],
            "encryption_key": {"cert": "configured-public"} if stage == "U" else {},
        }
        after: c.Record = {**before, "encryption_key": {}}
        instance["attributes"] = before
        instance["private"] = "bnVsbA=="
        instance["sensitive_attributes"] = [
            [{"type": "get_attr", "value": "encryption_key"}],
            [{"type": "get_attr", "value": "signing_keys"}],
        ]
        identity: c.Record = {
            "address": "auth0_client.synthetic",
            "mode": "managed",
            "type": "auth0_client",
            "name": "synthetic",
            "provider_name": c.PROVIDER,
        }
        mask: c.Record = {"encryption_key": True, "signing_keys": True}
        change_record: c.Record = {
            "actions": ["update"],
            "before": before,
            "after": after,
            "after_unknown": {},
            "before_sensitive": mask,
            "after_sensitive": mask,
        }
        show.update(
            {
                "applyable": stage == "U",
                "resource_drift": [],
                "variables": {
                    "domain": {"value": "127.0.0.1:12345"},
                    "b2_encryption_config": {"value": None},
                },
                "prior_state": {
                    "values": {
                        "root_module": {
                            "resources": [
                                {
                                    **identity,
                                    "schema_version": 0,
                                    "values": before,
                                    "sensitive_values": mask,
                                }
                            ]
                        }
                    }
                },
                "resource_changes": [{**identity, "change": change_record}]
                if stage == "U"
                else [],
            }
        )
        binary = field(1, 3) + field(14, c.TF_VERSION.encode()) + field(26, 1)
        binary += field(21, c.string(show["timestamp"]).encode()) + field(
            28, b"provisioning_token"
        )
        if stage == "U":
            binary += field(25, 1)
        if stage == "V" or mutation == "mode":
            binary += field(17, 2)
        for name, value, kind in (
            ("domain", "127.0.0.1:12345", b'"string"'),
            (
                "b2_encryption_config",
                {"cert": "stale"} if mutation == "variable" else None,
                b'["map","string"]',
            ),
        ):
            binary += field(
                2, field(1, name.encode()) + field(2, field(1, packed([kind, value])))
            )
        binary += field(
            13,
            field(1, b"local")
            + field(2, field(1, packed({"path": None, "workspace_dir": None})))
            + field(3, b"default"),
        )
        if stage == "U" or mutation == "managed":
            values = [before, after] if mutation != "one_value" else [after]
            change = field(1, 0 if mutation == "action" else 3)
            change += b"".join(field(2, field(1, packed(value))) for value in values)
            mark = field(1, field(1, b"encryption_key"))
            change += field(3, mark) + field(4, mark)
            private = b"null" if mutation == "private" else b'{"_new_extra_shim":{}}'
            resource = (
                field(8, b'provider["registry.terraform.io/auth0/auth0"]')
                + field(9, change)
                + field(10, private)
                + field(13, b"auth0_client.synthetic")
            )
            binary += field(3, resource)
            if mutation == "duplicate":
                binary += field(3, resource)
        current = copy.deepcopy(previous)
        if mutation == "current_state":
            current_instance = c.mapping(
                c.sequence(c.mapping(c.sequence(current["resources"])[0])["instances"])[
                    0
                ]
            )
            c.mapping(current_instance["attributes"])["name"] = "unbound"
        normalized = {**previous, "serial": 0, "lineage": ""}
        if mutation == "previous_state":
            normalized["lineage"] = "unbound"
        members.update(
            {
                "tfplan": binary,
                "tfstate": c.encode(current),
                "tfstate-prev": c.encode(normalized),
            }
        )
        if mutation == "extra_member":
            members["unbound.txt"] = b"public"
        return members, show, schema, c.encode(previous)

    def test_update_and_verify_binary_rules_use_original_six_member_archive(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import (
            Scanner,
            b2_binary_plan_document,
            b2u_binary_plan_document,
        )
        from isolation import write_private

        source = Path(__file__).resolve().parents[1] / "cases/client_key_material"
        for case in c.B2U_CASES:
            for stage in ("U", "V"):
                mutations: tuple[str, ...] = (
                    "none",
                    "variable",
                    "current_state",
                    "previous_state",
                    "extra_member",
                )
                mutations += (
                    ("mode", "action", "one_value", "private", "duplicate")
                    if stage == "U"
                    else ("managed",)
                )
                for mutation in mutations:
                    with (
                        self.subTest(case=case, stage=stage, mutation=mutation),
                        tempfile.TemporaryDirectory() as folder,
                    ):
                        members, show, schema, previous = self.model(stage, mutation)
                        archive = io.BytesIO()
                        with zipfile.ZipFile(
                            archive, "w", compression=zipfile.ZIP_DEFLATED
                        ) as stream:
                            for name, raw in members.items():
                                stream.writestr(name, raw)
                        path = Path(folder) / c.B2U_PLAN_FILES[stage]
                        write_private(path, archive.getvalue())
                        scanner = Scanner(
                            {}, collect_locations=True, collect_spans=True
                        )
                        args = (
                            scanner,
                            case,
                            stage,
                            show,
                            schema,
                            (source / "main.tf").read_bytes(),
                            (source / ".terraform.lock.hcl").read_bytes(),
                            previous,
                        )
                        if mutation == "none":
                            scanner.artifact(path)
                            b2u_binary_plan_document(*args)
                            self.assertEqual(len(scanner.member_hashes), 6)
                            with self.assertRaises(c.Invalid):
                                b2_binary_plan_document(*args)
                        else:
                            # Unknown members are rejected by the original archive parser.
                            with self.assertRaises(c.Invalid):
                                scanner.artifact(path)
                                b2u_binary_plan_document(*args)


class B2ConfiguredRemovalPlanTests(unittest.TestCase):
    """Independent JSON plans distinguish refreshed prior and planned update values."""

    def plan(self, case: str, stage: str) -> tuple[contract.Record, contract.Record]:
        import copy

        import contract as c

        old_case = "B2C" if case == "B2UP" else "B2H"
        value, before_b = B2PlanTests().plan(old_case, "N")
        prior = c.mapping(
            c.sequence(
                c.mapping(
                    c.mapping(c.mapping(value["prior_state"])["values"])["root_module"]
                )["resources"]
            )[0]
        )
        c.mapping(before_b["sensitive_values"])["encryption_key"] = True
        c.mapping(prior["sensitive_values"])["encryption_key"] = True
        if stage == "N":
            return value, before_b
        before = copy.deepcopy(prior)
        after = copy.deepcopy(prior)
        c.mapping(after["values"])["encryption_key"] = {}
        if stage == "V":
            before = copy.deepcopy(after)
        value["prior_state"] = {
            "format_version": "1.0",
            "terraform_version": c.TF_VERSION,
            "values": {"root_module": {"resources": [copy.deepcopy(before)]}},
        }
        c.mapping(value["variables"])["b2_encryption_config"] = {"value": None}
        value["resource_drift"] = []
        value["applyable"] = stage == "U"
        value["planned_values"] = {
            "root_module": {"resources": [after]} if stage == "U" else {}
        }
        identity = {
            key: before[key]
            for key in ("address", "mode", "type", "name", "provider_name")
        }
        value["resource_changes"] = (
            [
                {
                    **identity,
                    "change": {
                        "actions": ["update"],
                        "before": before["values"],
                        "after": after["values"],
                        "after_unknown": {},
                        "before_sensitive": before["sensitive_values"],
                        "after_sensitive": after["sensitive_values"],
                    },
                }
            ]
            if stage == "U"
            else []
        )
        c.choice(case, c.B2U_CASES)
        c.choice(stage, ("N", "U", "V"))
        return value, before

    def test_all_new_plan_stages_preserve_prior_state_and_remove_only_planned_value(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import (
            b2_read_plan_document,
            b2_schema_document,
            b2u_bootstrap_plan_document,
            b2u_read_plan_document,
        )

        fixture = B2ConfiguredRemovalStateTests()
        for case in c.B2U_CASES:
            old_case = "B2C" if case == "B2UP" else "B2H"
            baseline = fixture.attributes(fixture.state(case, "B", 41))
            created = b2u_bootstrap_plan_document(
                B2PlanTests().bootstrap(old_case),
                case,
                "public-ca",
                fixture.channels(case),
                "127.0.0.1:12345",
                b2_schema_document(B2PlanTests().schema()),
            )
            self.assertEqual(
                c.mapping(created["values"])["encryption_key"],
                baseline["encryption_key"],
            )
            for stage in ("N", "U", "V"):
                with self.subTest(case=case, stage=stage):
                    value, before = self.plan(case, stage)
                    result = b2u_read_plan_document(
                        c.strict_json(c.encode(value)),
                        case,
                        stage,
                        "public-server",
                        "public-ca",
                        fixture.channels(case),
                        before,
                        baseline,
                        "127.0.0.1:12345",
                    )
                    expected = baseline["encryption_key"] if stage == "N" else {}
                    self.assertEqual(
                        c.mapping(result["values"])["encryption_key"], expected
                    )
                    if stage == "U":
                        self.assertEqual(
                            c.mapping(before["values"])["encryption_key"],
                            baseline["encryption_key"],
                        )
                    with self.assertRaises(c.Invalid):
                        b2_read_plan_document(
                            value,
                            case,
                            stage,
                            "public-server",
                            "public-ca",
                            fixture.channels(case),
                            before,
                            baseline,
                            "127.0.0.1:12345",
                        )

    def test_update_rejects_stale_variables_drift_unknowns_masks_and_extra_mutations(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2u_read_plan_document

        fixture = B2ConfiguredRemovalStateTests()
        for case in c.B2U_CASES:
            for mutation in (
                "variable",
                "empty_variable",
                "null",
                "null_member",
                "empty_string",
                "replacement_value",
                "replace",
                "delete",
                "create",
                "noop",
                "unknown",
                "before",
                "after",
                "mask",
                "drift",
                "extra_resource",
                "not_applyable",
            ):
                value, before = self.plan(case, "U")
                detail = c.mapping(
                    c.mapping(c.sequence(value["resource_changes"])[0])["change"]
                )
                if mutation == "variable":
                    c.mapping(value["variables"])["b2_encryption_config"] = {
                        "value": c.mapping(before["values"])["encryption_key"]
                    }
                elif mutation == "empty_variable":
                    c.mapping(value["variables"])["b2_encryption_config"] = {
                        "value": {}
                    }
                elif mutation in (
                    "null",
                    "null_member",
                    "empty_string",
                    "replacement_value",
                ):
                    alternatives: dict[str, c.JSON] = {
                        "null": None,
                        "null_member": {"cert": None},
                        "empty_string": {"cert": ""},
                        "replacement_value": {"cert": "unapproved-replacement"},
                    }
                    c.mapping(detail["after"])["encryption_key"] = alternatives[
                        mutation
                    ]
                elif mutation in ("replace", "delete", "create", "noop"):
                    detail["actions"] = (
                        ["delete", "create"]
                        if mutation == "replace"
                        else ["no-op" if mutation == "noop" else mutation]
                    )
                elif mutation == "unknown":
                    detail["after_unknown"] = {"encryption_key": True}
                elif mutation in ("before", "after"):
                    c.mapping(detail[mutation])["app_type"] = "native"
                elif mutation == "mask":
                    c.mapping(detail["after_sensitive"])["client_metadata"] = True
                elif mutation == "drift":
                    value["resource_drift"] = value["resource_changes"]
                elif mutation == "extra_resource":
                    c.sequence(value["resource_changes"]).append(
                        c.sequence(value["resource_changes"])[0]
                    )
                else:
                    value["applyable"] = False
                with (
                    self.subTest(case=case, mutation=mutation),
                    self.assertRaises(c.Invalid),
                ):
                    b2u_read_plan_document(
                        value,
                        case,
                        "U",
                        "public-server",
                        "public-ca",
                        fixture.channels(case),
                        before,
                        fixture.attributes(fixture.state(case, "B", 41)),
                        "127.0.0.1:12345",
                    )

    def test_saved_plan_epoch_is_checked_before_original_consumption(self) -> None:
        import copy
        from unittest.mock import patch

        from test_contract import B2ConfiguredRemovalCheckpointTests

        import contract as c
        from artifact_scan import bind_saved_b2_apply, bind_saved_b2u_apply
        from isolation import write_private

        for case in c.B2U_CASES:
            for stage in c.B2U_STAGES:
                checkpoint = case + ("_B_08" if stage == "B" else "_" + stage + "_03")
                boundary = B2ConfiguredRemovalCheckpointTests().checkpoint(checkpoint)
                with (
                    self.subTest(case=case, stage=stage),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    root = Path(folder)
                    work = root / "work"
                    work.mkdir(mode=0o700)
                    capture = root / "capture"
                    capture.mkdir(mode=0o700)
                    stage_capture = capture / stage
                    stage_capture.mkdir(mode=0o700)
                    path = work / c.B2U_PLAN_FILES[stage]
                    write_private(path, b"unit-original-plan")
                    show = (
                        B2PlanTests().bootstrap("B2C" if case == "B2UP" else "B2H")
                        if stage == "B"
                        else self.plan(case, stage)[0]
                    )
                    show_bytes = c.encode(show)
                    write_private(stage_capture / "show_plan.stdout", show_bytes)
                    rows = [
                        row
                        for row in c.B2U_COMMANDS
                        if row.case_id == case and row.stage == stage
                    ]
                    refs = {
                        row.command: "checkpoints/" + row.checkpoint + "/manifest.json"
                        for row in rows
                    }
                    seals = {refs[name]: "6" * 64 for name in ("plan", "show_plan")}
                    raw: c.Record = {
                        "path": path.name,
                        "sha256": c.sha256(path.read_bytes()),
                        "bytes": path.stat().st_size,
                        "state": boundary["starting_state"],
                        "input_binding": boundary["input_binding"],
                        "service": boundary["service_before"],
                        "consumed": False,
                        "plan_checkpoint_ref": refs["plan"],
                        "show_checkpoint_ref": refs["show_plan"],
                        "show_sha256": c.sha256(show_bytes),
                    }
                    args = (
                        path,
                        raw,
                        c.mapping(boundary["input_binding"]),
                        c.mapping(boundary["starting_state"]),
                        c.mapping(boundary["service_before"]),
                        checkpoint,
                        seals,
                    )
                    self.assertEqual(bind_saved_b2u_apply(*args), raw)
                    self.assertIs(raw["consumed"], True)
                    with self.assertRaisesRegex(
                        c.Invalid, "b2_saved_plan_identity_consumption"
                    ):
                        bind_saved_b2u_apply(*args)
                    with self.assertRaises(c.Invalid):
                        bind_saved_b2_apply(*args)
                    altered = copy.deepcopy(raw)
                    altered["consumed"] = False
                    other_stage = "U" if stage in ("B", "N") else "N"
                    other_checkpoint = case + "_" + other_stage + "_03"
                    changed_binding = c.mapping(
                        B2ConfiguredRemovalCheckpointTests().checkpoint(
                            other_checkpoint
                        )["input_binding"]
                    )
                    altered["input_binding"] = changed_binding
                    with (
                        patch("artifact_scan.verify_snapshot_copy") as observed,
                        self.assertRaisesRegex(c.Invalid, "b2u_saved_plan_epoch"),
                    ):
                        bind_saved_b2u_apply(
                            path,
                            altered,
                            changed_binding,
                            c.mapping(raw["state"]),
                            c.mapping(raw["service"]),
                            checkpoint,
                            seals,
                        )
                    observed.assert_not_called()


class B2ConfiguredRemovalStateTests(unittest.TestCase):
    """Whole-state fixtures preserve public normalization and applied private bytes."""

    def state(self, case: str, stage: str, serial: int) -> contract.Record:
        import contract as c

        old_case = "B2C" if case == "B2UP" else "B2H"
        value = B2StateTests().state(old_case, "B" if stage == "B" else "N", serial)
        if stage in ("U", "V"):
            self.attributes(value)["encryption_key"] = {}
        c.choice(case, c.B2U_CASES)
        c.choice(stage, c.B2U_STAGES)
        return value

    def attributes(self, value: contract.Record) -> contract.Record:
        import contract as c

        resource = c.mapping(c.sequence(value["resources"])[0])
        return c.mapping(c.mapping(c.sequence(resource["instances"])[0])["attributes"])

    def channels(self, case: str) -> dict[str, str]:
        return B2StateTests().channels("B2C" if case == "B2UP" else "B2H")

    def test_eight_states_require_exact_engine_map_and_pinned_private_metadata(
        self,
    ) -> None:
        import copy

        import contract as c
        from artifact_scan import b2_state_original, b2u_attributes, b2u_state_original

        for case in c.B2U_CASES:
            baseline = self.state(case, "B", 41)
            for stage in c.B2U_STAGES:
                value = self.state(
                    case, stage, 41 + (0, 1, 3, 3)[c.B2U_STAGES.index(stage)]
                )
                with self.subTest(case=case, stage=stage):
                    self.assertEqual(
                        b2u_state_original(
                            c.encode(value),
                            case,
                            stage,
                            "public-server",
                            "public-ca",
                            self.channels(case),
                            baseline,
                        ),
                        value,
                    )
                    with self.assertRaises(c.Invalid):
                        b2_state_original(
                            c.encode(value),
                            case,
                            stage,
                            "public-server",
                            "public-ca",
                            self.channels(case),
                            None,
                        )
                    mutations: tuple[tuple[str, c.JSON], ...] = (
                        ("encryption_key", None),
                        ("encryption_key", {"cert": None}),
                        ("encryption_key", {"cert": ""}),
                        ("signing_keys", []),
                        ("client_secret", "unit-forbidden"),
                        ("unrelated_nested", {"inner": []}),
                    )
                    for field, wrong in mutations:
                        changed = copy.deepcopy(value)
                        self.attributes(changed)[field] = wrong
                        with self.subTest(field=field), self.assertRaises(c.Invalid):
                            b2u_attributes(
                                self.attributes(changed),
                                case,
                                stage,
                                "public-server",
                                "public-ca",
                                self.channels(case),
                                self.attributes(baseline),
                            )
                    changed = copy.deepcopy(value)
                    instance = c.mapping(
                        c.sequence(
                            c.mapping(c.sequence(changed["resources"])[0])["instances"]
                        )[0]
                    )
                    instance["private"] = base64.b64encode(
                        b'{"_new_extra_shim":{}}'
                    ).decode()
                    with self.assertRaises(c.Invalid):
                        b2u_state_original(
                            c.encode(changed),
                            case,
                            stage,
                            "public-server",
                            "public-ca",
                            self.channels(case),
                            baseline,
                        )

    def test_exact_serial_backup_and_verify_identity_across_all_commands(self) -> None:
        import contract as c
        from artifact_scan import b2_state_transition, b2u_state_transition

        for case in c.B2U_CASES:
            before: bytes | None = None
            backup: bytes | None = None
            for row in c.B2U_COMMANDS:
                if row.case_id != case:
                    continue
                after, next_backup = before, backup
                if row.command == "apply" and row.stage in ("B", "N", "U"):
                    after = c.encode(
                        self.state(
                            case,
                            row.stage,
                            41 + (0, 1, 3, 3)[c.B2U_STAGES.index(row.stage)],
                        )
                    )
                    next_backup = before
                b2u_state_transition(before, after, backup, next_backup, row.checkpoint)
                if row.command == "apply" and row.stage in ("N", "U"):
                    assert before is not None and after is not None
                    prior_serial = c.integer(c.mapping(c.strict_json(before))["serial"])
                    rejected_increments = (0, 1, 3) if row.stage == "U" else (0, 2, 3)
                    for increment in rejected_increments:
                        changed = c.mapping(c.strict_json(after))
                        changed["serial"] = prior_serial + increment
                        with (
                            self.subTest(stage=row.stage, increment=increment),
                            self.assertRaises(c.Invalid),
                        ):
                            b2u_state_transition(
                                before,
                                c.encode(changed),
                                backup,
                                next_backup,
                                row.checkpoint,
                            )
                    changed = c.mapping(c.strict_json(after))
                    changed["lineage"] = "different-lineage"
                    with self.assertRaises(c.Invalid):
                        b2u_state_transition(
                            before,
                            c.encode(changed),
                            backup,
                            next_backup,
                            row.checkpoint,
                        )
                    with self.assertRaises(c.Invalid):
                        b2u_state_transition(
                            before, after, backup, before + b" ", row.checkpoint
                        )
                    if row.stage == "U":
                        unchanged = c.mapping(c.strict_json(before))
                        unchanged["serial"] = prior_serial + 2
                        with self.assertRaisesRegex(
                            c.Invalid, "b2_no_change_state_generation"
                        ):
                            b2u_state_transition(
                                before,
                                c.encode(unchanged),
                                backup,
                                before,
                                row.checkpoint,
                            )
                        with self.assertRaisesRegex(
                            c.Invalid, "b2_changed_state_backup_generation"
                        ):
                            b2_state_transition(
                                before, after, backup, next_backup, "apply"
                            )
                    with (
                        self.subTest(checkpoint=row.checkpoint),
                        self.assertRaises(c.Invalid),
                    ):
                        b2u_state_transition(
                            before, before, backup, backup, row.checkpoint
                        )
                    with self.assertRaises(c.Invalid):
                        b2u_state_transition(
                            before, after, backup, backup, row.checkpoint
                        )
                if row.stage == "V":
                    assert after is not None
                    with self.assertRaises(c.Invalid):
                        b2u_state_transition(
                            before, after + b" ", backup, next_backup, row.checkpoint
                        )
                before, backup = after, next_backup

    def test_live_binding_retains_actual_partial_service_without_null_inference(
        self,
    ) -> None:
        import contract as c
        from artifact_scan import b2u_live_state_binding
        from isolation import write_private

        for case in c.B2U_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                outputs = Path(folder)
                work = outputs / "work"
                work.mkdir(mode=0o700)
                service: c.Record = {
                    "exists": True,
                    "revision": 2,
                    "method": "client_secret_post",
                    "secret_channel": "G",
                    "state_sha256": "5" * 64,
                    "effect_refs": ["effect-1", "effect-2"],
                }
                value = self.state(case, "N", 42)
                write_private(work / "terraform.tfstate", c.encode(value))
                write_private(
                    work / "terraform.tfstate.backup",
                    c.encode(self.state(case, "B", 41)),
                )
                bound = b2u_live_state_binding(
                    outputs, case, case + "_U_03", "N", service, incomplete=True
                )
                self.assertEqual(bound["service_revision"], 2)
                self.assertEqual(
                    bound["encryption_value"],
                    "public_configuration" if case == "B2UP" else "configured_hazard",
                )
                with self.assertRaises(c.Invalid):
                    b2u_live_state_binding(outputs, case, case + "_U_03", "N", service)
                self.attributes(value)["encryption_key"] = None
                (work / "terraform.tfstate").write_bytes(c.encode(value))
                with self.assertRaises(c.Invalid):
                    b2u_live_state_binding(
                        outputs, case, case + "_U_03", "N", service, incomplete=True
                    )
                self.attributes(value)["encryption_key"] = {}
                (work / "terraform.tfstate").write_bytes(c.encode(value))
                bound = b2u_live_state_binding(
                    outputs, case, case + "_U_03", "U", service, incomplete=True
                )
                self.assertEqual(bound["encryption_value"], "removed_empty_map")


class B2ConfiguredRemovalRegistryTests(unittest.TestCase):
    """Immutable generations use the existing private registry verifier."""

    def test_private_generations_remain_immutable_and_old_profiles_reject(self) -> None:
        import copy

        import contract as c
        from artifact_scan import registry_extends, verify_registry
        from isolation import input_role, write_private

        for case in c.B2U_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                content = c.encode(
                    {
                        "cert": "unit-public"
                        if case == "B2UP"
                        else "unit-configured-hazard"
                    }
                )
                name0, name1 = "b2u-configuration-0.json", "b2u-configuration-1.json"
                write_private(root / name0, content)

                def entry(
                    name: str, raw: bytes, checkpoint: str | None, case: str = case
                ) -> c.Record:
                    producer, role = input_role(name, case)
                    return {
                        "path": name,
                        "sha256": c.sha256(raw),
                        "type": "file",
                        "bytes": len(raw),
                        "producer": producer,
                        "checkpoint_id": checkpoint,
                        "class": role,
                    }

                previous: c.Record = {
                    "schema": "b2u_input_registry_v1",
                    "entries": [entry(name0, content, None)],
                }
                self.assertEqual(
                    verify_registry(root, previous, case, b2u=True), previous
                )
                write_private(root / name1, b"null\n")
                current: c.Record = {
                    "schema": "b2u_input_registry_v1",
                    "entries": [
                        entry(name0, content, None),
                        entry(name1, b"null\n", case + "_U_01"),
                    ],
                }
                registry_extends(previous, current, b2u=True)
                self.assertEqual(
                    verify_registry(root, current, case, b2u=True), current
                )
                self.assertEqual((root / name0).read_bytes(), content)
                for flags in (
                    {},
                    {"b2": True},
                    {"c5": True},
                    {"b2": True, "b2u": True},
                ):
                    with self.subTest(flags=flags), self.assertRaises(c.Invalid):
                        verify_registry(root, current, case, **flags)
                    with self.assertRaises(c.Invalid):
                        registry_extends(previous, current, **flags)
                for field, replacement in (
                    ("sha256", "f" * 64),
                    ("bytes", 1),
                    ("type", "directory"),
                    ("producer", "server"),
                    ("checkpoint_id", case + "_B_01"),
                    ("class", "helper"),
                ):
                    changed = copy.deepcopy(current)
                    c.mapping(c.sequence(changed["entries"])[0])[field] = replacement
                    with self.subTest(field=field), self.assertRaises(c.Invalid):
                        registry_extends(previous, changed, b2u=True)
                changed = copy.deepcopy(current)
                c.mapping(c.sequence(changed["entries"])[1])["sha256"] = c.sha256(
                    b"null "
                )
                with self.assertRaises(c.Invalid):
                    verify_registry(root, changed, case, b2u=True)
                for broken in (
                    {
                        **current,
                        "entries": list(reversed(c.sequence(current["entries"]))),
                    },
                    {**current, "entries": c.sequence(current["entries"])[1:]},
                ):
                    with self.assertRaises(c.Invalid):
                        verify_registry(root, broken, case, b2u=True)
                (root / name0).write_bytes(content + b" ")
                with self.assertRaises(c.Invalid):
                    verify_registry(root, current, case, b2u=True)


if __name__ == "__main__":
    # The single Scanner and registry retain both new and old profile regressions.
    unittest.main()
