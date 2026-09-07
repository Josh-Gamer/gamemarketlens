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


if __name__ == "__main__":
    unittest.main()
