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


if __name__ == "__main__":
    unittest.main()
